import 'package:flutter/material.dart';
import 'detailed_gait_analysis.dart';

class RecordedMonitorScreen extends StatelessWidget {
  const RecordedMonitorScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFFF5F3F3),
        elevation: 1,
        shadowColor: Colors.black.withValues(alpha: 0.05),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back, color: Color(0xFF434653)),
          onPressed: () => Navigator.pop(context),
        ),
        title: const Text(
          'Recorded Monitor',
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
            padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 20.0),
            child: Column(
              children: [
                // 1. Recorded Video Viewport Frame
                Container(
                  width: double.infinity,
                  height: 216,
                  decoration: BoxDecoration(
                    color: Colors.black,
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.12), blurRadius: 12, offset: const Offset(0, 4)),
                    ],
                  ),
                  child: Stack(
                    children: [
                      const Center(
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Icon(Icons.play_circle_fill, size: 54, color: Colors.white70),
                            SizedBox(height: 8),
                            Text('AI Recorded Motion & Pose Skeleton', style: TextStyle(color: Colors.white70, fontSize: 13)),
                          ],
                        ),
                      ),
                      Positioned(
                        top: 12,
                        right: 12,
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                          decoration: BoxDecoration(
                            color: Colors.black.withValues(alpha: 0.6),
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Row(
                            children: [
                              Container(
                                width: 8,
                                height: 8,
                                decoration: const BoxDecoration(color: Color(0xFF2563EB), shape: BoxShape.circle),
                              ),
                              const SizedBox(width: 6),
                              const Text('RECORDED 1080P', style: TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600)),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),

                // 2. Status Section Card
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0x4DC3C6D5)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.05), blurRadius: 8, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Row(
                    children: [
                      Container(
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(
                          color: const Color(0xFFA0F0F0).withValues(alpha: 0.3),
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(Icons.video_library_outlined, color: Color(0xFF004848), size: 20),
                      ),
                      const SizedBox(width: 12),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('Recorded Stream', style: TextStyle(fontSize: 16, color: Color(0xFF434653))),
                          const SizedBox(height: 2),
                          Row(
                            children: [
                              Container(
                                width: 8,
                                height: 8,
                                decoration: const BoxDecoration(color: Color(0xFF003C90), shape: BoxShape.circle),
                              ),
                              const SizedBox(width: 6),
                              const Text('Saved Session', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Color(0xFF1B1C1C))),
                            ],
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),

                // 🌟 3. 与 HomeDashboard 完全一致的 LATEST ASSESSMENT Card
                Container(
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: const Color(0xFFE2E8F0)),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(alpha: 0.05),
                        blurRadius: 16,
                        offset: const Offset(0, 4),
                      )
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                const Text('LATEST ASSESSMENT', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w800, color: Color(0xFF003C90), letterSpacing: 0.5)),
                                const SizedBox(height: 10),

                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                                  decoration: BoxDecoration(
                                    color: const Color(0xFFDCFCE7),
                                    border: Border.all(color: const Color(0xFF86EFAC)),
                                    borderRadius: BorderRadius.circular(10),
                                  ),
                                  child: const Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Icon(Icons.check_circle_rounded, color: Color(0xFF16A34A), size: 18),
                                      SizedBox(width: 6),
                                      Text(
                                        'LOW RISK',
                                        style: TextStyle(fontSize: 18, fontWeight: FontWeight.w900, color: Color(0xFF15803D), letterSpacing: -0.3),
                                      ),
                                    ],
                                  ),
                                ),

                                const SizedBox(height: 12),
                                SizedBox(
                                  width: 150,
                                  child: Divider(color: Colors.grey.shade200, height: 1),
                                ),
                                const SizedBox(height: 10),
                                const Row(
                                  children: [
                                    Text('Stroke Risk Trend', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Color(0xFF121C2A))),
                                    SizedBox(width: 6),
                                    Icon(Icons.south_west, size: 14, color: Color(0xFF16A34A)),
                                    SizedBox(width: 2),
                                    Text('-2%', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w800, color: Color(0xFF16A34A))),
                                  ],
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(width: 8),

                          const SizedBox(
                            width: 78,
                            height: 78,
                            child: Stack(
                              alignment: Alignment.center,
                              children: [
                                SizedBox(
                                  width: 72,
                                  height: 72,
                                  child: CircularProgressIndicator(
                                    value: 0.18,
                                    strokeWidth: 7,
                                    backgroundColor: Color(0xFFE2E8F0),
                                    valueColor: AlwaysStoppedAnimation<Color>(Color(0xFF16A34A)),
                                  ),
                                ),
                                Column(
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    Text('18%', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: Color(0xFF121C2A))),
                                    Text('SCORE', style: TextStyle(fontSize: 7, fontWeight: FontWeight.w700, color: Color(0xFF64748B))),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      GestureDetector(
                        onTap: () {
                          Navigator.push(context, MaterialPageRoute(builder: (context) => const DetailedGaitAnalysisScreen()));
                        },
                        child: Container(
                          width: double.infinity,
                          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                          decoration: BoxDecoration(
                            color: const Color(0xFFF8FAFC),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: const Color(0xFFE2E8F0)),
                          ),
                          child: const Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('Assessment Time:', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF64748B))),
                                  SizedBox(height: 2),
                                  Text('Today, 10:26 AM', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF0F172A))),
                                ],
                              ),
                              Row(
                                children: [
                                  Text('View Details', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Color(0xFF003C90))),
                                  SizedBox(width: 4),
                                  Icon(Icons.arrow_forward_rounded, size: 14, color: Color(0xFF003C90)),
                                ],
                              ),
                            ],
                          ),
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