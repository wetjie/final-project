import 'package:flutter/material.dart';
import 'screens/login_screen.dart';

void main() {
  runApp(const GaitSafeApp());
}

class GaitSafeApp extends StatelessWidget {
  const GaitSafeApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'GaitSafe AI',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        fontFamily: 'Inter',
        useMaterial3: true,
      ),
      home: const LoginScreen(),
    );
  }
}