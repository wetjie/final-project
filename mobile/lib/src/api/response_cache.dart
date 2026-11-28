/// The last answers of the server's GET requests, kept on the phone so the next opening shows them at once while the
/// app fetches fresh ones (docs/mobile-performance.md, 28 Nov 2026). One signed-in member at a time: signing in or out
/// clears it. The file lives in the app's private storage.
library;

import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';

import 'api_client.dart';

class ResponseCache {
  /// [file] null keeps the answers in memory only (tests).
  ResponseCache(this._file, {this.maxEntries = 300});

  final File? _file;
  final int maxEntries;
  final _entries = <String, Map<String, dynamic>>{}; // a Dart map keeps insertion order: oldest first

  /// When the kept answers were last written (the end of the last full load).
  DateTime? savedAt;

  bool get isEmpty => _entries.isEmpty;

  static String _key(String path, Map<String, String>? query) {
    if (query == null || query.isEmpty) return path;
    final keys = query.keys.toList()..sort();
    return '$path?${[for (final k in keys) '$k=${query[k]}'].join('&')}';
  }

  void put(String path, Map<String, String>? query, ApiResponse response) {
    final key = _key(path, query);
    _entries.remove(key);
    _entries[key] = {'data': response.data, 'meta': response.meta};
    while (_entries.length > maxEntries) {
      _entries.remove(_entries.keys.first);
    }
  }

  ApiResponse? get(String path, Map<String, String>? query) {
    final e = _entries[_key(path, query)];
    return e == null ? null : ApiResponse(e['data'], (e['meta'] as Map).cast<String, dynamic>());
  }

  Future<void> load() async {
    final f = _file;
    if (f == null || !f.existsSync()) return;
    try {
      final body = jsonDecode(await f.readAsString()) as Map<String, dynamic>;
      _entries
        ..clear()
        ..addAll((body['entries'] as Map<String, dynamic>).cast<String, Map<String, dynamic>>());
      savedAt = DateTime.tryParse(body['saved_at'] as String? ?? '');
    } catch (e) {
      debugPrint('kept data not readable, ignored: $e'); // a broken file only costs the quick start
      _entries.clear();
      savedAt = null;
    }
  }

  Future<void> save() async {
    savedAt = DateTime.now();
    final f = _file;
    if (f == null) return;
    // write a new file, then swap it in, so a crash never leaves half a file
    final tmp = File('${f.path}.tmp');
    await tmp.writeAsString(jsonEncode({'saved_at': savedAt!.toIso8601String(), 'entries': _entries}), flush: true);
    await tmp.rename(f.path);
  }

  Future<void> clear() async {
    _entries.clear();
    savedAt = null;
    final f = _file;
    if (f != null && f.existsSync()) await f.delete();
  }
}
