import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Where the refresh token is kept between app starts. The access token is never stored.
abstract class TokenStore {
  Future<String?> readRefreshToken();
  Future<void> writeRefreshToken(String token);
  Future<void> clear();

  /// Small choices kept on the phone across openings and sign-outs: the person a member looked at last (an id, used
  /// only while that person is still on the member's account; docs/app-issues.md U46) and the text size (U42).
  Future<String?> readKept(String key);
  Future<void> writeKept(String key, String value);
}

/// Android Keystore / iOS Keychain / WebCrypto-encrypted storage on the web.
class SecureTokenStore implements TokenStore {
  static const _key = 'gaitsafe_refresh_token';
  final _storage = const FlutterSecureStorage();

  @override
  Future<String?> readRefreshToken() => _storage.read(key: _key);

  @override
  Future<void> writeRefreshToken(String token) => _storage.write(key: _key, value: token);

  @override
  Future<void> clear() => _storage.delete(key: _key);

  @override
  Future<String?> readKept(String key) => _storage.read(key: 'gaitsafe_kept_$key');

  @override
  Future<void> writeKept(String key, String value) => _storage.write(key: 'gaitsafe_kept_$key', value: value);
}

/// For tests.
class MemoryTokenStore implements TokenStore {
  String? token;

  @override
  Future<String?> readRefreshToken() async => token;

  @override
  Future<void> writeRefreshToken(String value) async => token = value;

  @override
  Future<void> clear() async => token = null;

  final kept = <String, String>{};

  @override
  Future<String?> readKept(String key) async => kept[key];

  @override
  Future<void> writeKept(String key, String value) async => kept[key] = value;
}
