import 'package:flutter/material.dart';

class DetailedGaitAnalysisScreen extends StatelessWidget {
  const DetailedGaitAnalysisScreen({super.key});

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
          'Assessment Result',
          style: TextStyle(
            fontSize: 20,
            fontWeight: FontWeight.w700,
            color: Color(0xFF003C90),
            letterSpacing: -0.7,
          ),
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.share_outlined, color: Color(0xFF003C90)),
            onPressed: () {},
          ),
        ],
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
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0xFFDADBDA)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 12, offset: const Offset(0, 4)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Row(
                        children: [
                          Icon(Icons.assessment_outlined, color: Color(0xFF003C90), size: 20),
                          SizedBox(width: 8),
                          Text('Gait Assessment Overview', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Color(0xFF003C90))),
                        ],
                      ),
                      const SizedBox(height: 16),
                      Row(
                        children: [
                          Expanded(child: _buildMetaItem('Assessment ID', 'GS-2023-1024')),
                          Expanded(child: _buildMetaItem('Analysis Time', '10:25 AM')),
                        ],
                      ),
                      const SizedBox(height: 12),
                      Row(
                        children: [
                          Expanded(child: _buildMetaItem('Captured Duration', '15s')),
                          Expanded(child: _buildMetaItem('Date', 'Oct 24, 2023')),
                        ],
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
                    border: Border.all(color: const Color(0xFFE6E6E5)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 12, offset: const Offset(0, 4)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Overall Stroke Risk', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Color(0xFF434653))),
                      const SizedBox(height: 4),
                      const Text('18%', style: TextStyle(fontSize: 28, fontWeight: FontWeight.w700, color: Color(0xFF2E7D32))),
                      const SizedBox(height: 2),
                      const Text('Safety Threshold: <35%', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF434653))),
                      const SizedBox(height: 16),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 16),
                        decoration: BoxDecoration(
                          color: const Color(0xFF003C90).withValues(alpha: 0.04),
                          border: Border.all(color: const Color(0xFF003C90).withValues(alpha: 0.08)),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Column(
                          children: [
                            const Text('Risk Level', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Color(0xFF434653))),
                            const SizedBox(height: 10),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 8),
                              decoration: BoxDecoration(
                                color: const Color(0xFFE8F5E9),
                                borderRadius: BorderRadius.circular(9999),
                              ),
                              child: const Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Icon(Icons.check_circle, color: Color(0xFF2E7D32), size: 20),
                                  SizedBox(width: 8),
                                  Text('LOW', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800, color: Color(0xFF2E7D32))),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 20),
                      const Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text('Confidence', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: Color(0xFF434653))),
                          Text('94%', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: Color(0xFF003C90))),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Stack(
                        children: [
                          Container(height: 10, width: double.infinity, decoration: BoxDecoration(color: const Color(0xFFE4E2E2), borderRadius: BorderRadius.circular(9999))),
                          FractionallySizedBox(
                            widthFactor: 0.94,
                            child: Container(height: 10, decoration: BoxDecoration(color: const Color(0xFF003C90), borderRadius: BorderRadius.circular(9999))),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      const Center(
                        child: Text('Data quality is high for this session.', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF434653))),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(child: _buildDetailMetricCard('Walking Speed', '1.15', 'm/s', Icons.directions_run, const Color(0xFF2563EB), const Color(0xFFEFF6FF), 'Normal')),
                    const SizedBox(width: 12),
                    Expanded(child: _buildDetailMetricCard('Cadence', '95', 'steps/min', Icons.straighten, const Color(0xFFEA580C), const Color(0xFFFFF7ED), 'Optimal')),
                  ],
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(child: _buildDetailMetricCard('Stride Length', '0.72', 'm', Icons.height, const Color(0xFF9333EA), const Color(0xFFFAF5FF), 'Consistent')),
                    const SizedBox(width: 12),
                    Expanded(child: _buildDetailMetricCard('Step Width', '0.12', 'm', Icons.unfold_more, const Color(0xFF0D9488), const Color(0xFFF0FDFA), 'Normal')),
                  ],
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(child: _buildDetailMetricCard('Balance', '94', '%', Icons.balance, const Color(0xFF2E7D32), const Color(0xFFE8F5E9), 'Normal')),
                    const SizedBox(width: 12),
                    const Expanded(child: SizedBox()),
                  ],
                ),
                const SizedBox(height: 16),
                Container(
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: const Color(0xFFE8F5E9),
                    border: const Border(left: BorderSide(color: Color(0xFF2E7D32), width: 4)),
                    borderRadius: const BorderRadius.only(topRight: Radius.circular(12), bottomRight: Radius.circular(12)),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.04), blurRadius: 8, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: const Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(Icons.verified, color: Color(0xFF2E7D32), size: 24),
                      SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Recommendation', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Color(0xFF1B5E20))),
                            SizedBox(height: 8),
                            Text(
                              'Continue Daily Monitoring. No Immediate Medical Attention Required.',
                              style: TextStyle(fontSize: 14, fontWeight: FontWeight.w400, color: Color(0xFF434653), height: 1.4),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                SizedBox(
                  width: double.infinity,
                  height: 45,
                  child: ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF003C90),
                      elevation: 0,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                    onPressed: () => Navigator.pop(context),
                    child: const Text('Return to Dashboard', style: TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w600)),
                  ),
                ),
                const SizedBox(height: 12),
                Center(
                  child: TextButton.icon(
                    onPressed: () {},
                    icon: const Icon(Icons.download_outlined, color: Color(0xFF003C90), size: 18),
                    label: const Text('Download Full PDF Report', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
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

  Widget _buildMetaItem(String label, String value) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF434653))),
        const SizedBox(height: 2),
        Text(value, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Color(0xFF1B1C1C))),
      ],
    );
  }

  Widget _buildDetailMetricCard(
    String title,
    String value,
    String unit,
    IconData icon,
    Color iconColor,
    Color bgIconColor,
    String badgeText,
  ) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        border: Border.all(color: const Color(0xFFEBEBEA)),
        borderRadius: BorderRadius.circular(12),
        boxShadow: [
          BoxShadow(color: Colors.black.withValues(alpha: 0.06), blurRadius: 12, offset: const Offset(0, 4)),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(color: bgIconColor, borderRadius: BorderRadius.circular(8)),
                child: Icon(icon, color: iconColor, size: 20),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(color: const Color(0xFFA1F4A8), borderRadius: BorderRadius.circular(9999)),
                child: Text(badgeText, style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w600, color: Color(0xFF295A01))),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text(title, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Color(0xFF434653))),
          const SizedBox(height: 4),
          Row(
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [
              Text(value, style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w700, color: Color(0xFF1B1C1C))),
              const SizedBox(width: 4),
              Text(unit, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w500, color: Color(0xFF434653))),
            ],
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