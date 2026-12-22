import 'package:http/http.dart' as http;

/// Browsers decide their own connection timing.
http.Client defaultHttpClient(Duration connect) => http.Client();
