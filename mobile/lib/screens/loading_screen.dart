import 'package:flutter/material.dart';

class LoadingScreen extends StatelessWidget {
  final String message;

  const LoadingScreen({super.key, this.message = "Loading, please wait..."});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFDFE2F6), // 与登录页背景呼应的轻柔底色
      body: Center(
        child: Container(
          width: 280,
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 32),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(24),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.08),
                blurRadius: 20,
                offset: const Offset(0, 4),
              ),
            ],
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // 🌟 奔跑的萌趣 GIF 动图
              SizedBox(
                width: 110,
                height: 110,
                child: Image.asset(
                  'lib/assets/yeah.gif',
                  fit: BoxFit.contain,
                  // 某些情况下加上 repeat 或 frameBuilder 可以强制触发动图帧循环
                  frameBuilder: (context, child, frame, wasSynchronouslyLoaded) {
                    if (wasSynchronouslyLoaded) return child;
                    return AnimatedSwitcher(
                      duration: const Duration(milliseconds: 200),
                      child: child,
                    );
                  },
                ),
              ),
              const SizedBox(height: 20),

              // 提示文本
              Text(
                message,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.w600,
                  color: Color(0xFF003C90),
                  letterSpacing: 0.2,
                ),
              ),
              const SizedBox(height: 16),

              // 底部优雅的加载进度条
              const SizedBox(
                width: 140,
                child: LinearProgressIndicator(
                  backgroundColor: Color(0xFFEFF4FF),
                  valueColor: AlwaysStoppedAnimation<Color>(Color(0xFF003C90)),
                  minHeight: 4,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}