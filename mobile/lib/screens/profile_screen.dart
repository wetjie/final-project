import 'package:flutter/material.dart';
import 'login_screen.dart';
import 'settings_screen.dart';
import 'edit_profile_screen.dart';

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFFF5F3F3),
        elevation: 1,
        shadowColor: Colors.black.withValues(alpha: 0.05),
        automaticallyImplyLeading: false,
        title: const Text(
          'Profile',
          style: TextStyle(
            fontSize: 20,
            fontWeight: FontWeight.w700,
            color: Color(0xFF003C90),
            letterSpacing: -0.7,
          ),
        ),
      ),
      body: Stack(
        children: [
          Container(
            decoration: const BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [Color(0xFFEBF3FE), Color(0xFFF8F9FF)],
              ),
            ),
          ),
          Positioned.fill(child: CustomPaint(painter: BackgroundWavePainter())),
          SingleChildScrollView(
            physics: const BouncingScrollPhysics(),
            padding: const EdgeInsets.all(16.0),
            child: Column(
              children: [
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(vertical: 24, horizontal: 20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0xFFEDEEF2)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.04), blurRadius: 10, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Column(
                    children: [
                      SizedBox(
                        width: 120,
                        height: 120,
                        child: Stack(
                          alignment: Alignment.center,
                          children: [
                            Container(
                              width: 120,
                              height: 120,
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                color: Colors.blue.shade100,
                              ),
                              child: ClipRRect(
                                borderRadius: BorderRadius.circular(150),
                                child: Image.asset(
                                  'lib/assets/images.png',
                                  fit: BoxFit.cover,
                                  errorBuilder: (ctx, err, stack) => const Icon(Icons.person, size: 80, color: Color(0xFF003C90)),
                                ),
                              ),
                            ),
                            Positioned(
                              right: 4,
                              bottom: 4,
                              child: Container(
                                width: 30,
                                height: 30,
                                decoration: BoxDecoration(
                                  color: const Color(0xFFFFFDFD),
                                  shape: BoxShape.circle,
                                  border: Border.all(color: const Color(0xFFADACAC)),
                                ),
                                child: const Icon(Icons.camera_alt, color: Color(0xFF003C90), size: 14),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 16),
                      const Text('John Tan', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700, color: Color(0xFF1B1C1C))),
                      const SizedBox(height: 4),
                      const Text('john.tan@example.com', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w400, color: Color(0xFF434653))),
                      const SizedBox(height: 4),
                      const Text('+6012-345 678', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w400, color: Color(0xFF6B7280))),
                      const SizedBox(height: 20),
                      SizedBox(
                        width: 234,
                        height: 40,
                        child: OutlinedButton(
                          style: OutlinedButton.styleFrom(
                            side: const BorderSide(color: Color(0xFF003C90)),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                          onPressed: () {
                            Navigator.push(context, MaterialPageRoute(builder: (context) => const EditProfileScreen()));
                          },
                          child: const Text('Edit Profile', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0xFFEDEEF2)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.04), blurRadius: 10, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          const Row(
                            children: [
                              Icon(Icons.elderly_outlined, color: Color(0xFF003C90), size: 22),
                              SizedBox(width: 8),
                              Text('Monitored Elder Profile', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Color(0xFF1B1C1C))),
                            ],
                          ),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                            decoration: BoxDecoration(color: const Color(0xFFEFF4FF), borderRadius: BorderRadius.circular(8)),
                            child: const Text('Son/Daughter', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: const Color(0xFFF8F9FF),
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: const Color(0xFFE6EEFF)),
                        ),
                        child: Row(
                          children: [
                            Container(
                              width: 46,
                              height: 46,
                              decoration: const BoxDecoration(color: Color(0xFFDEE9FC), shape: BoxShape.circle),
                              child: const Icon(Icons.person, color: Color(0xFF003C90), size: 26),
                            ),
                            const SizedBox(width: 14),
                            const Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('Ah Hock Tan', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Color(0xFF121C2A))),
                                  SizedBox(height: 2),
                                  Text('Age: 72  •  Gender: Male', style: TextStyle(fontSize: 13, color: Color(0xFF434653))),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(24),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: Colors.black.withValues(alpha: 0.1)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.05), blurRadius: 4, offset: const Offset(0, 1)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Row(
                        children: [
                          Icon(Icons.important_devices, color: Color(0xFF003C90), size: 20),
                          SizedBox(width: 8),
                          Text('Monitoring Device Status', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Color(0xFF1B1C1C))),
                        ],
                      ),
                      const SizedBox(height: 16),
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(color: const Color(0xFFF5F3F3), borderRadius: BorderRadius.circular(8)),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Row(
                              children: [
                                Icon(Icons.videocam_outlined, color: Color(0xFF003C90), size: 20),
                                SizedBox(width: 8),
                                Text('Camera', style: TextStyle(fontSize: 14, color: Color(0xFF1B1C1C))),
                              ],
                            ),
                            Row(
                              children: [
                                Container(width: 6, height: 6, decoration: const BoxDecoration(color: Color(0xFF16A34A), shape: BoxShape.circle)),
                                const SizedBox(width: 6),
                                const Text('Online', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF16A34A))),
                              ],
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 12),
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(color: const Color(0xFFF5F3F3), borderRadius: BorderRadius.circular(8)),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Row(
                              children: [
                                Icon(Icons.sensors, color: Color(0xFF003C90), size: 20),
                                SizedBox(width: 8),
                                Text('Sensor', style: TextStyle(fontSize: 14, color: Color(0xFF1B1C1C))),
                              ],
                            ),
                            Row(
                              children: [
                                Container(width: 6, height: 6, decoration: const BoxDecoration(color: Color(0xFF16A34A), shape: BoxShape.circle)),
                                const SizedBox(width: 6),
                                const Text('Online', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF16A34A))),
                              ],
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                GestureDetector(
                  onTap: () {
                    Navigator.push(context, MaterialPageRoute(builder: (context) => const SettingsScreen()));
                  },
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      border: Border.all(color: const Color(0xFFC3C6D5)),
                      borderRadius: BorderRadius.circular(12),
                      boxShadow: [
                        BoxShadow(color: Colors.black.withValues(alpha: 0.04), blurRadius: 6, offset: const Offset(0, 2)),
                      ],
                    ),
                    child: const Row(
                      children: [
                        Icon(Icons.settings_outlined, color: Color(0xFF004848), size: 22),
                        SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text('Settings', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Colors.black)),
                              SizedBox(height: 2),
                              Text('Notification, alert threshold and language settings.', style: TextStyle(fontSize: 13, color: Color(0xFF434653))),
                            ],
                          ),
                        ),
                        Icon(Icons.arrow_forward_ios, size: 14, color: Color(0xFF737784)),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 25),
                SizedBox(
                  width: double.infinity,
                  height: 40,
                  child: ElevatedButton.icon(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFFBA1A1A),
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                    onPressed: () {
                      Navigator.pushReplacement(context, MaterialPageRoute(builder: (context) => const LoginScreen()));
                    },
                    icon: const Icon(Icons.logout, color: Colors.white, size: 16),
                    label: const Text('Log Out', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Colors.white)),
                  ),
                ),
                const SizedBox(height: 24),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class BackgroundWavePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint1 = Paint()
      ..color = const Color(0xFF003C90).withValues(alpha: 0.04)
      ..style = PaintingStyle.fill;
    final paint2 = Paint()
      ..color = const Color(0xFF003C90).withValues(alpha: 0.02)
      ..style = PaintingStyle.fill;

    final path1 = Path();
    path1.moveTo(0, size.height * 0.12);
    path1.cubicTo(size.width * 0.35, size.height * 0.02, size.width * 0.65, size.height * 0.22, size.width, size.height * 0.10);
    path1.lineTo(size.width, 0);
    path1.lineTo(0, 0);
    path1.close();

    final path2 = Path();
    path2.moveTo(0, size.height * 0.20);
    path2.cubicTo(size.width * 0.4, size.height * 0.28, size.width * 0.75, size.height * 0.08, size.width, size.height * 0.18);
    path2.lineTo(size.width, 0);
    path2.lineTo(0, 0);
    path2.close();

    canvas.drawPath(path2, paint2);
    canvas.drawPath(path1, paint1);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}