import 'package:flutter/material.dart';

class ForgotScreen extends StatefulWidget {
  const ForgotScreen({super.key});

  @override
  State<ForgotScreen> createState() => _ForgotScreenState();
}

class _ForgotScreenState extends State<ForgotScreen> {
  final TextEditingController _emailController = TextEditingController(text: "name@healthcare.com");

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFDFE2F6),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 24.0),
            child: Container(
              width: 355,
              padding: const EdgeInsets.symmetric(horizontal: 27.0, vertical: 28.0),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(26),
                boxShadow: [
                  BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 20, offset: const Offset(0, 4)),
                ],
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Center(
                    child: Container(
                      width: 68,
                      height: 68,
                      decoration: BoxDecoration(borderRadius: BorderRadius.circular(30)),
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(30),
                        child: Image.asset(
                          'lib/assets/logo.png',
                          fit: BoxFit.cover,
                          errorBuilder: (ctx, err, stack) => Container(
                            color: const Color(0xFF003C90).withValues(alpha: 0.1),
                            child: const Icon(Icons.directions_walk, size: 38, color: Color(0xFF003C90)),
                          ),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 8),
                  const Center(child: Text('GaitSafe AI', style: TextStyle(fontSize: 24, fontWeight: FontWeight.w700, color: Color(0xFF003C90), letterSpacing: -0.6))),
                  const SizedBox(height: 4),
                  const Center(child: Text('AIOT-BASED VISION GAIT\nANALYSIS SYSTEM', textAlign: TextAlign.center, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF006B5F), letterSpacing: 0.35))),
                  const SizedBox(height: 28),
                  const Text('Forgot Password?', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: Color(0xFF121C2A))),
                  const SizedBox(height: 8),
                  const Text("Enter your email address and we'll send you a link to reset your password.", style: TextStyle(fontSize: 13, fontWeight: FontWeight.w400, color: Color(0xFF434653), height: 1.4)),
                  const SizedBox(height: 22),
                  const Text('Email address', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF434653))),
                  const SizedBox(height: 6),
                  SizedBox(
                    height: 50,
                    child: TextField(
                      controller: _emailController,
                      style: const TextStyle(fontSize: 15, color: Color(0xFF434653)),
                      decoration: InputDecoration(
                        hintText: 'name@healthcare.com',
                        hintStyle: const TextStyle(color: Color(0xFF6B7280), fontSize: 15),
                        prefixIcon: const UnconstrainedBox(child: Icon(Icons.email_outlined, size: 20, color: Color(0xFFC3C6D5))),
                        filled: true,
                        fillColor: const Color(0xFFF8F9FF),
                        contentPadding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
                        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFFC3C6D5))),
                        focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFF003C90), width: 1.5)),
                      ),
                    ),
                  ),
                  const SizedBox(height: 24),
                  SizedBox(
                    width: double.infinity,
                    height: 45,
                    child: ElevatedButton(
                      style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF003C90), elevation: 0, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(9999))),
                      onPressed: () {
                        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Reset link sent to your email!')));
                      },
                      child: const Text('Reset Password', style: TextStyle(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w600)),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Center(
                    child: GestureDetector(
                      onTap: () => Navigator.pop(context),
                      child: const Padding(
                        padding: EdgeInsets.symmetric(vertical: 4.0),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(Icons.arrow_back, size: 14, color: Color(0xFF003C90)),
                            SizedBox(width: 4),
                            Text('Back to Login', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
                          ],
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),
                  Center(
                    child: Container(
                      padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 16),
                      decoration: BoxDecoration(color: const Color(0xFFDEE9FC), borderRadius: BorderRadius.circular(9999), border: Border.all(color: const Color(0xFF003C90).withValues(alpha: 0.1))),
                      child: const Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(Icons.verified_user_outlined, size: 13, color: Color(0xFF003C90)),
                          SizedBox(width: 6),
                          Text('Protected by Secure Authentication', style: TextStyle(fontSize: 12, color: Color(0xFF003C90))),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}