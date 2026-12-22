import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:http/io_client.dart';

/// Phones: a connection that gets no answer gives up after [connect] instead of the system's 20 s or more
/// (docs/mobile-performance.md, 28 Nov 2026).
http.Client defaultHttpClient(Duration connect) => IOClient(HttpClient()..connectionTimeout = connect);
