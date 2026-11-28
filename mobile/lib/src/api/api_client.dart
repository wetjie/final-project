/// HTTP client for the Papa Go (GaitSafe AI) backend (`/api/v1`, docs/api.md).
///
/// Every response is the `{data, error, meta}` envelope. The access token is
/// kept in memory only; the refresh token lives in a [TokenStore]. When the
/// access token expires the client refreshes once (refresh tokens rotate and
/// work only once, so concurrent refreshes share one request) and repeats the
/// call.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import 'http_client_web.dart' if (dart.library.io) 'http_client_io.dart';
import 'response_cache.dart';
import 'token_store.dart';

class ApiException implements Exception {
  ApiException(this.status, this.code, this.message, [this.details]);

  /// HTTP status; 0 when the server could not be reached.
  final int status;
  final String code;
  final String message;
  final Map<String, dynamic>? details;

  bool get isUnauthorized => status == 401;
  bool get isNetwork => status == 0;

  /// One line per invalid field for a 422, otherwise the message.
  String describe() {
    final d = details;
    if (d == null || d.isEmpty) return message;
    return d.entries.map((e) => '${e.key}: ${e.value}').join('\n');
  }

  @override
  String toString() => 'ApiException($status, $code, $message)';
}

class ApiResponse {
  ApiResponse(this.data, this.meta);
  final dynamic data;
  final Map<String, dynamic> meta;
}

class ApiClient {
  ApiClient({required String baseUrl, required this.tokens, http.Client? httpClient})
    : baseUrl = baseUrl.endsWith('/') ? baseUrl.substring(0, baseUrl.length - 1) : baseUrl,
      _http = httpClient ?? defaultHttpClient(connectTimeout),
      _cacheOnly = false;

  /// Answers GET requests from [cache] only and sends nothing: the screens are built from the last answers while the
  /// app opens (docs/mobile-performance.md). Anything else fails.
  ApiClient.fromCache(ResponseCache this.cache)
    : baseUrl = '',
      tokens = MemoryTokenStore(),
      _http = http.Client(),
      _cacheOnly = true;

  final String baseUrl;
  final TokenStore tokens;
  final http.Client _http;
  final bool _cacheOnly;

  /// Keeps the answers of GET requests for the next opening; null keeps nothing.
  ResponseCache? cache;
  static const timeout = Duration(seconds: 20);

  /// How long a new connection may take before it is given up (and a reading request tried once more).
  static const connectTimeout = Duration(seconds: 5);

  String? _accessToken;
  Future<bool>? _refreshing;

  /// Called when the session can no longer be refreshed (signed out elsewhere, expired).
  void Function()? onSessionLost;

  bool get hasAccessToken => _accessToken != null;

  Future<void> saveTokens(Map<String, dynamic> pair) async {
    _accessToken = pair['access_token'] as String;
    await tokens.writeRefreshToken(pair['refresh_token'] as String);
  }

  Future<void> clearTokens() async {
    _accessToken = null;
    await tokens.clear();
  }

  Future<ApiResponse> get(String path, {Map<String, String>? query}) async {
    if (_cacheOnly) {
      return cache!.get(path, query) ?? (throw ApiException(0, 'not_cached', 'Not kept on this phone.'));
    }
    ApiResponse res;
    try {
      res = await _send('GET', path, query: query);
    } on ApiException catch (e) {
      // a connection that got no answer (about 1 in 5 from the owner's hotspot to Azure, docs/mobile-performance.md):
      // reading again is harmless, so once more; changes (POST, PUT, ...) are never repeated
      if (e.code != 'network_error') rethrow;
      res = await _send('GET', path, query: query);
    }
    cache?.put(path, query, res);
    return res;
  }

  Future<ApiResponse> post(String path, [Object? body]) => _send('POST', path, body: body);

  Future<ApiResponse> put(String path, Object body) => _send('PUT', path, body: body);

  Future<ApiResponse> patch(String path, Object body) => _send('PATCH', path, body: body);

  Future<ApiResponse> delete(String path, [Object? body]) => _send('DELETE', path, body: body);

  /// Multipart upload (one file field plus text fields).
  Future<ApiResponse> upload(
    String path, {
    required String field,
    required List<int> bytes,
    required String filename,
    Map<String, String>? fields,
  }) {
    return _authorised(() async {
      final req = http.MultipartRequest('POST', _uri(path))
        ..headers.addAll(_headers(json: false))
        ..fields.addAll(fields ?? const {})
        ..files.add(http.MultipartFile.fromBytes(field, bytes, filename: filename));
      final streamed = await _http.send(req).timeout(const Duration(minutes: 2));
      return http.Response.fromStream(streamed);
    });
  }

  /// Calls that do not need a token (login, register, refresh).
  Future<ApiResponse> postPublic(String path, Object body) async {
    final res = await _guard(
      () => _http.post(_uri(path), headers: _headers(auth: false), body: jsonEncode(body)).timeout(timeout),
    );
    return _decode(res);
  }

  /// Exchanges the stored refresh token for a new pair. False if there is none or it is no longer valid.
  Future<bool> refresh() {
    return _refreshing ??= _doRefresh().whenComplete(() => _refreshing = null);
  }

  Future<bool> _doRefresh() async {
    final token = await tokens.readRefreshToken();
    if (token == null) return false;
    try {
      final res = await postPublic('/auth/refresh', {'refresh_token': token});
      await saveTokens((res.data as Map<String, dynamic>)['tokens'] as Map<String, dynamic>);
      return true;
    } on ApiException catch (e) {
      if (e.isUnauthorized) {
        await clearTokens();
        return false;
      }
      rethrow;
    }
  }

  Future<ApiResponse> _send(String method, String path, {Object? body, Map<String, String>? query}) {
    return _authorised(() {
      final req = http.Request(method, _uri(path, query))..headers.addAll(_headers());
      if (body != null) req.body = jsonEncode(body);
      return _http.send(req).timeout(timeout).then(http.Response.fromStream);
    });
  }

  /// GET an image (e.g. the live picture). Null when the server has none (404); other errors throw as usual.
  Future<Uint8List?> getImage(String path) => getBytes(path, accept: 'image/jpeg', expect: 'image/');

  /// GET binary content of the expected type; null on 404; other errors throw as usual.
  Future<Uint8List?> getBytes(String path, {required String accept, required String expect}) async {
    if (_accessToken == null && !await refresh()) {
      _lost();
      throw ApiException(401, 'unauthorized', 'Please sign in again.');
    }
    Future<http.Response> call() =>
        _http.get(_uri(path), headers: {..._headers(json: false), 'Accept': accept}).timeout(const Duration(minutes: 1));
    var res = await _guard(call);
    if (res.statusCode == 401 && await refresh()) {
      res = await _guard(call);
    }
    if (res.statusCode == 401) _lost();
    if (res.statusCode == 200 && (res.headers['content-type'] ?? '').startsWith(expect)) return res.bodyBytes;
    if (res.statusCode == 404) return null;
    _decode(res);
    throw ApiException(res.statusCode, 'bad_response', 'The server sent an unexpected reply (HTTP ${res.statusCode}).');
  }

  Future<ApiResponse> _authorised(Future<http.Response> Function() call) async {
    if (_accessToken == null && !await refresh()) {
      _lost();
      throw ApiException(401, 'unauthorized', 'Please sign in again.');
    }
    var res = await _guard(call);
    if (res.statusCode == 401 && await refresh()) {
      res = await _guard(call);
    }
    if (res.statusCode == 401) _lost();
    return _decode(res);
  }

  void _lost() {
    _accessToken = null;
    onSessionLost?.call();
  }

  Future<http.Response> _guard(Future<http.Response> Function() call) async {
    if (_cacheOnly) throw ApiException(0, 'not_cached', 'Not kept on this phone.'); // never the network
    try {
      return await call();
    } on TimeoutException {
      throw ApiException(0, 'timeout', 'The server did not answer in time. Check the connection and try again.');
    } on http.ClientException {
      throw ApiException(
        0,
        'network_error',
        'Cannot reach the GaitSafe AI server. Check the connection and try again.',
      );
    }
  }

  Uri _uri(String path, [Map<String, String>? query]) =>
      Uri.parse('$baseUrl$path').replace(queryParameters: query == null || query.isEmpty ? null : query);

  Map<String, String> _headers({bool json = true, bool auth = true}) => {
    'Accept': 'application/json',
    if (json) 'Content-Type': 'application/json',
    if (auth && _accessToken != null) 'Authorization': 'Bearer $_accessToken',
  };

  ApiResponse _decode(http.Response res) {
    Map<String, dynamic> body;
    try {
      body = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
    } catch (_) {
      throw ApiException(
        res.statusCode,
        'bad_response',
        'The server sent an unexpected reply (HTTP ${res.statusCode}).',
      );
    }
    final error = body['error'];
    if (error is Map<String, dynamic> || res.statusCode >= 400) {
      final e = error is Map<String, dynamic> ? error : const <String, dynamic>{};
      throw ApiException(
        res.statusCode,
        (e['code'] ?? 'http_${res.statusCode}') as String,
        (e['message'] ?? 'Request failed (HTTP ${res.statusCode}).') as String,
        e['details'] as Map<String, dynamic>?,
      );
    }
    return ApiResponse(body['data'], (body['meta'] as Map<String, dynamic>?) ?? const {});
  }
}
