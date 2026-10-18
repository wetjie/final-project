import 'package:flutter/material.dart';
import 'main_dashboard_wrapper.dart';
import 'register_screen.dart';
import 'forgot_screen.dart';
import 'loading_screen.dart'; // 🌟 导入刚刚创建的加载页面

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  bool _rememberMe = true;
  bool _obscurePassword = true;

  final TextEditingController _emailController = TextEditingController();
  final TextEditingController _passwordController = TextEditingController();

  // 🌟 登录点击处理函数：带有可爱的加载动画
  void _handleLogin() async {
    // 1. 打开全屏加载弹窗
    showDialog(
      context: context,
      barrierDismissible: false, // 阻止用户点击空白处关闭
      builder: (context) => const LoadingScreen(message: "Logging in to GaitSafe..."),
    );

    // 2. 模拟向后端服务器验证账号密码（耗时 2 秒）
    await Future.delayed(const Duration(seconds: 2));

    // 3. 关闭加载弹窗
    if (context.mounted) Navigator.pop(context);

    // 4. 跳转进入主面板
    if (context.mounted) {
      Navigator.pushReplacement(
        context,
        MaterialPageRoute(builder: (context) => const MainDashboardWrapper()),
      );
    }
  }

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
              padding: const EdgeInsets.symmetric(horizontal: 24.0, vertical: 28.0),
              decoration: BoxDecoration(
                color: const Color(0xFFFFFFFF),
                borderRadius: BorderRadius.circular(26),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.06),
                    blurRadius: 20,
                    offset: const Offset(0, 4),
                  ),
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
                  const SizedBox(height: 12),
                  const Center(
                    child: Text(
                      'GaitSafe AI',
                      style: TextStyle(fontSize: 24, fontWeight: FontWeight.w700, color: Color(0xFF003C90), letterSpacing: -0.6),
                    ),
                  ),
                  const SizedBox(height: 4),
                  const Center(
                    child: Text(
                      'AIOT-BASED VISION GAIT ANALYSIS SYSTEM',
                      textAlign: TextAlign.center,
                      style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF006B5F), letterSpacing: 0.35),
                    ),
                  ),
                  const SizedBox(height: 28),
                  const Text('Email', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF434653))),
                  const SizedBox(height: 6),
                  SizedBox(
                    height: 50,
                    child: TextField(
                      controller: _emailController,
                      style: const TextStyle(fontSize: 15, color: Color(0xFF434653)),
                      decoration: InputDecoration(
                        hintText: 'name@example.com',
                        hintStyle: const TextStyle(color: Color(0xFFC3C6D5), fontSize: 15),
                        prefixIcon: const UnconstrainedBox(child: Icon(Icons.email_outlined, size: 20, color: Color(0xFF737784))),
                        filled: true,
                        fillColor: const Color(0xFFEFF4FF),
                        contentPadding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
                        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0x80C3C6D5))),
                        focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFF003C90), width: 1.5)),
                      ),
                    ),
                  ),
                  const SizedBox(height: 18),
                  const Text('Password', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF434653))),
                  const SizedBox(height: 6),
                  SizedBox(
                    height: 50,
                    child: TextField(
                      controller: _passwordController,
                      obscureText: _obscurePassword,
                      style: const TextStyle(fontSize: 15, color: Color(0xFF434653)),
                      decoration: InputDecoration(
                        hintText: 'Enter your password',
                        hintStyle: const TextStyle(color: Color(0xFFC3C6D5), fontSize: 15),
                        prefixIcon: const UnconstrainedBox(child: Icon(Icons.lock_outline, size: 20, color: Color(0xFF737784))),
                        suffixIcon: IconButton(
                          icon: Icon(_obscurePassword ? Icons.visibility_off_outlined : Icons.visibility_outlined, size: 20, color: const Color(0xFF737784)),
                          onPressed: () => setState(() => _obscurePassword = !_obscurePassword),
                        ),
                        filled: true,
                        fillColor: const Color(0xFFEFF4FF),
                        contentPadding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
                        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0x80C3C6D5))),
                        focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFF003C90), width: 1.5)),
                      ),
                    ),
                  ),
                  const SizedBox(height: 30),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Row(
                        children: [
                          SizedBox(
                            width: 16,
                            height: 16,
                            child: Checkbox(
                              value: _rememberMe,
                              activeColor: const Color(0xFF003C90),
                              side: const BorderSide(color: Color(0xFFC3C6D5)),
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
                              onChanged: (val) => setState(() => _rememberMe = val ?? false),
                            ),
                          ),
                          const SizedBox(width: 8),
                          const Text('Remember Me', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF434653))),
                        ],
                      ),
                      GestureDetector(
                        onTap: () {
                          Navigator.push(context, MaterialPageRoute(builder: (context) => const ForgotScreen()));
                        },
                        child: const Text('Forgot Password?', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
                      ),
                    ],
                  ),
                  const SizedBox(height: 30),
                  SizedBox(
                    width: double.infinity,
                    height: 45,
                    child: ElevatedButton(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFF003C90),
                        elevation: 0,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                      ),
                      onPressed: _handleLogin, // 🌟 绑定加载动画登录方法
                      child: const Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Text('Login', style: TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w600)),
                          SizedBox(width: 8),
                          Icon(Icons.arrow_forward, color: Colors.white, size: 16),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 30),
                  Center(
                    child: Container(
                      padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 16),
                      decoration: BoxDecoration(
                        color: const Color(0xFFDEE9FC),
                        borderRadius: BorderRadius.circular(9999),
                        border: Border.all(color: const Color(0xFF003C90).withValues(alpha: 0.1)),
                      ),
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
                  const SizedBox(height: 25),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Text("Don't have an account?  ", style: TextStyle(fontSize: 13, color: Color(0xFF434653))),
                      GestureDetector(
                        onTap: () {
                          Navigator.push(context, MaterialPageRoute(builder: (context) => const RegisterScreen()));
                        },
                        child: const Text('Register', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
                      ),
                    ],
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