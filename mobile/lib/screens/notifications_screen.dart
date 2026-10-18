import 'package:flutter/material.dart';
import 'recorded_monitor_screen.dart';

class NotificationsScreen extends StatelessWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFFF5F3F3),
        elevation: 1,
        shadowColor: Colors.black.withValues(alpha: 0.05),
        automaticallyImplyLeading: false,
        title: const Text(
          'Notifications',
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
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Recent',
                  style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF434653), letterSpacing: 0.5),
                ),
                const SizedBox(height: 10),
                Container(
                  padding: const EdgeInsets.all(18),
                  decoration: BoxDecoration(
                    color: const Color(0xFFCDD2E2).withValues(alpha: 0.25),
                    border: const Border(left: BorderSide(color: Color(0xFFBA1A1A), width: 4)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.05), blurRadius: 8, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        width: 44,
                        height: 44,
                        decoration: const BoxDecoration(color: Color(0xFFFFDAD6), shape: BoxShape.circle),
                        child: const Icon(Icons.warning_rounded, color: Color(0xFF93000A), size: 24),
                      ),
                      const SizedBox(width: 14),
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text('High Stroke Risk', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Color(0xFF1B1C1C))),
                                Text('10:21 AM', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Color(0xFFBA1A1A))),
                              ],
                            ),
                            SizedBox(height: 4),
                            Text('Abnormal gait pattern detected.', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w400, color: Color(0xFF434653))),
                            SizedBox(height: 8),
                            Text('Today', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF737784))),
                          ],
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
                    border: Border.all(color: const Color(0xFFF4F2F1)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.08), blurRadius: 16, offset: const Offset(0, 4)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          const Text('CRITICAL ALERT', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: Color(0xFFBA1A1A), letterSpacing: 0.7)),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                            decoration: BoxDecoration(color: const Color(0xFFFFDAD6), borderRadius: BorderRadius.circular(9999)),
                            child: const Text('Urgent', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Color(0xFF93000A))),
                          ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      const Text('High Stroke Risk', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: Color(0xFF1B1C1C))),
                      const SizedBox(height: 16),
                      Row(
                        children: [
                          Expanded(
                            child: Container(
                              padding: const EdgeInsets.all(14),
                              decoration: BoxDecoration(
                                color: const Color(0xFFFBF9F8),
                                border: Border.all(color: const Color(0xFFEFEDED)),
                                borderRadius: BorderRadius.circular(12),
                              ),
                              child: const Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('Risk Score', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF737784))),
                                  SizedBox(height: 4),
                                  Text('72%', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: Color(0xFFBA1A1A))),
                                ],
                              ),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Container(
                              padding: const EdgeInsets.all(14),
                              decoration: BoxDecoration(
                                color: const Color(0xFFFBF9F8),
                                border: Border.all(color: const Color(0xFFEFEDED)),
                                borderRadius: BorderRadius.circular(12),
                              ),
                              child: const Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('Alert Time', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF737784))),
                                  SizedBox(height: 4),
                                  Text('10:21 AM', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: Colors.black)),
                                ],
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 20),
                      const Text('Gait Anomaly (Snapshot)', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: Color(0xFFBB4646))),
                      const SizedBox(height: 10),
                      GestureDetector(
                        onTap: () {
                          Navigator.push(context, MaterialPageRoute(builder: (context) => const RecordedMonitorScreen()));
                        },
                        child: Container(
                          height: 180,
                          width: double.infinity,
                          decoration: BoxDecoration(
                            color: const Color(0xFFF5F3F3),
                            borderRadius: BorderRadius.circular(16),
                          ),
                          child: Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Container(
                                width: 48,
                                height: 48,
                                decoration: const BoxDecoration(color: Color(0xFFBB4646), shape: BoxShape.circle),
                                child: const Icon(Icons.play_arrow_rounded, color: Colors.white, size: 30),
                              ),
                              const SizedBox(height: 12),
                              const Text('Recorded Gait Snapshot View (Click to Play)', style: TextStyle(color: Color(0xFF737784), fontSize: 13, fontWeight: FontWeight.w400)),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                      Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(color: const Color(0xFFF5F3F3), borderRadius: BorderRadius.circular(12)),
                        child: const Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Icon(Icons.info_outline, size: 18, color: Color(0xFF363737)),
                            SizedBox(width: 10),
                            Expanded(
                              child: Text('Abnormal gait pattern detected. Please check the recorded video.', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w400, color: Color(0xFF1B1C1C), height: 1.4)),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 20),
                      SizedBox(
                        width: double.infinity,
                        height: 48,
                        child: ElevatedButton.icon(
                          style: ElevatedButton.styleFrom(
                            backgroundColor: const Color(0xFF003C90),
                            elevation: 0,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                          onPressed: () {
                            Navigator.push(context, MaterialPageRoute(builder: (context) => const RecordedMonitorScreen()));
                          },
                          icon: const Icon(Icons.visibility_outlined, color: Colors.white, size: 18),
                          label: const Text('View Recorded Video', style: TextStyle(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w600)),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Center(
                        child: TextButton(
                          onPressed: () {},
                          child: const Text('Dismiss Alert', style: TextStyle(fontSize: 14, color: Color(0xFF434653))),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
                Container(
                  padding: const EdgeInsets.all(18),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF5F3F3),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 10, offset: const Offset(0, 3)),
                    ],
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        width: 42,
                        height: 42,
                        decoration: const BoxDecoration(color: Color(0xFFC3D8FE), shape: BoxShape.circle),
                        child: const Icon(Icons.assignment_turned_in_outlined, color: Color(0xFF495E7E), size: 20),
                      ),
                      const SizedBox(width: 14),
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text('Assessment Completed', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Color(0xFF1B1C1C))),
                                Text('08:15 AM', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF737784))),
                              ],
                            ),
                            SizedBox(height: 4),
                            Text('Daily gait analysis for John Doe has been finalized.', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w400, color: Color(0xFF434653), height: 1.3)),
                            SizedBox(height: 8),
                            Text('Yesterday', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF737784))),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
                Row(
                  children: [
                    Expanded(child: Container(height: 1, color: const Color(0xFFC3C6D5))),
                    const Padding(
                      padding: EdgeInsets.symmetric(horizontal: 12.0),
                      child: Text('OLDER', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Color(0xFF737784), letterSpacing: 1.1)),
                    ),
                    Expanded(child: Container(height: 1, color: const Color(0xFFC3C6D5))),
                  ],
                ),
                const SizedBox(height: 16),
                Container(
                  padding: const EdgeInsets.all(18),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF5F3F3),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 10, offset: const Offset(0, 3)),
                    ],
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        width: 40,
                        height: 40,
                        decoration: const BoxDecoration(color: Color(0xFFA0F0F0), shape: BoxShape.circle),
                        child: const Icon(Icons.sync, color: Color(0xFF002020), size: 20),
                      ),
                      const SizedBox(width: 14),
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text('System Update', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Color(0xFF1B1C1C))),
                                Text('4:30 PM', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF737784))),
                              ],
                            ),
                            SizedBox(height: 4),
                            Text('GaitSafe AI v2.4 successfully deployed.', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w400, color: Color(0xFF434653))),
                            SizedBox(height: 8),
                            Text('3 days ago', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF737784))),
                          ],
                        ),
                      ),
                    ],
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