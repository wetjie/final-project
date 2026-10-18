import 'package:flutter/material.dart';
import 'detailed_gait_analysis.dart';

class GaitHistoryScreen extends StatefulWidget {
  const GaitHistoryScreen({super.key});

  @override
  State<GaitHistoryScreen> createState() => _GaitHistoryScreenState();
}

class _GaitHistoryScreenState extends State<GaitHistoryScreen> {
  String _selectedMetric = 'Walking Speed';
  String _selectedTimeRange = 'Week';

  Map<String, String> get _averageBoxData {
    if (_selectedTimeRange == 'Month') {
      switch (_selectedMetric) {
        case 'Cadence':
          return {'title': 'Average Cadence', 'value': '110', 'unit': 'steps/min', 'trend': '1% Improvement'};
        case 'Stride Length':
          return {'title': 'Average Stride Length', 'value': '0.67', 'unit': 'm', 'trend': 'Stable Baseline'};
        case 'Step Width':
          return {'title': 'Average Step Width', 'value': '0.13', 'unit': 'm', 'trend': 'Normal Range'};
        case 'Walking Speed':
        default:
          return {'title': 'Average Speed', 'value': '1.20', 'unit': 'm/s', 'trend': '2% Improvement'};
      }
    } else if (_selectedTimeRange == 'Year') {
      switch (_selectedMetric) {
        case 'Cadence':
          return {'title': 'Average Cadence', 'value': '108', 'unit': 'steps/min', 'trend': '3% Improvement'};
        case 'Stride Length':
          return {'title': 'Average Stride Length', 'value': '0.69', 'unit': 'm', 'trend': 'Improved Baseline'};
        case 'Step Width':
          return {'title': 'Average Step Width', 'value': '0.12', 'unit': 'm', 'trend': 'Optimal Range'};
        case 'Walking Speed':
        default:
          return {'title': 'Average Speed', 'value': '1.26', 'unit': 'm/s', 'trend': '5% Improvement'};
      }
    } else {
      switch (_selectedMetric) {
        case 'Cadence':
          return {'title': 'Average Cadence', 'value': '112', 'unit': 'steps/min', 'trend': '2% Improvement'};
        case 'Stride Length':
          return {'title': 'Average Stride Length', 'value': '0.68', 'unit': 'm', 'trend': 'Stable Baseline'};
        case 'Step Width':
          return {'title': 'Average Step Width', 'value': '0.12', 'unit': 'm', 'trend': 'Normal Range'};
        case 'Walking Speed':
        default:
          return {'title': 'Average Speed', 'value': '1.24', 'unit': 'm/s', 'trend': '4% Improvement'};
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final avgData = _averageBoxData;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFFF5F3F3),
        elevation: 1,
        shadowColor: Colors.black.withValues(alpha: 0.05),
        automaticallyImplyLeading: false,
        title: const Text(
          'History',
          style: TextStyle(
            fontSize: 20,
            fontWeight: FontWeight.w700,
            color: Color(0xFF003C90),
            letterSpacing: -0.7,
          ),
        ),
      ),
      // 🌟 全局统一的浅蓝灰渐变 + 波浪底纹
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
            padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 16.0),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Padding(
                  padding: EdgeInsets.only(left: 4.0, bottom: 16.0),
                  child: Text(
                    'Review your gait health evolution',
                    style: TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: Color(0xFF434653)),
                  ),
                ),

                // Trend Analysis Box
                Container(
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0xFFE2E8F0)),
                    borderRadius: BorderRadius.circular(20),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(alpha: 0.05),
                        blurRadius: 16,
                        offset: const Offset(0, 4),
                      ),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          const Text('Trend Analysis', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Color(0xFF1B1C1C))),
                          DropdownButtonHideUnderline(
                            child: DropdownButton<String>(
                              value: _selectedMetric,
                              icon: const Icon(Icons.keyboard_arrow_down_rounded, color: Color(0xFF003C90)),
                              style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: Color(0xFF003C90), fontFamily: 'Inter'),
                              items: const [
                                DropdownMenuItem(value: "Walking Speed", child: Text("Walking Speed")),
                                DropdownMenuItem(value: "Cadence", child: Text("Cadence")),
                                DropdownMenuItem(value: "Stride Length", child: Text("Stride Length")),
                                DropdownMenuItem(value: "Step Width", child: Text("Step Width")),
                              ],
                              onChanged: (val) {
                                if (val != null) {
                                  setState(() {
                                    _selectedMetric = val;
                                  });
                                }
                              },
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 8),

                      Row(
                        children: [
                          Row(
                            children: [
                              Container(width: 8, height: 8, decoration: const BoxDecoration(color: Color(0xFF003C90), shape: BoxShape.circle)),
                              const SizedBox(width: 6),
                              Text(_selectedMetric, style: const TextStyle(fontSize: 11, color: Color(0xFF434653))),
                            ],
                          ),
                          const SizedBox(width: 16),
                          Row(
                            children: [
                              Container(width: 12, height: 1.5, color: const Color(0xFF737784)),
                              const SizedBox(width: 6),
                              const Text('Baseline', style: TextStyle(fontSize: 11, color: Color(0xFF434653))),
                            ],
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),

                      Container(
                        padding: const EdgeInsets.all(4),
                        decoration: BoxDecoration(color: const Color(0xFFF1F5F9), borderRadius: BorderRadius.circular(12)),
                        child: Row(
                          children: ['Week', 'Month', 'Year'].map((time) {
                            final isSelected = _selectedTimeRange == time;
                            return Expanded(
                              child: GestureDetector(
                                onTap: () => setState(() => _selectedTimeRange = time),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(vertical: 8),
                                  alignment: Alignment.center,
                                  decoration: BoxDecoration(
                                    color: isSelected ? const Color(0xFF003C90) : Colors.transparent,
                                    borderRadius: BorderRadius.circular(8),
                                  ),
                                  child: Text(
                                    time,
                                    style: TextStyle(
                                      fontSize: 13,
                                      fontWeight: FontWeight.w600,
                                      color: isSelected ? Colors.white : const Color(0xFF434653),
                                    ),
                                  ),
                                ),
                              ),
                            );
                          }).toList(),
                        ),
                      ),
                      const SizedBox(height: 16),

                      SizedBox(
                        height: 200,
                        width: double.infinity,
                        child: CustomPaint(
                          painter: LineChartPainter(
                            metric: _selectedMetric,
                            timeRange: _selectedTimeRange,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),

                // 深色 Avg Card
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: const Color(0xFF1E293B),
                    borderRadius: BorderRadius.circular(20),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.08), blurRadius: 12, offset: const Offset(0, 4)),
                    ],
                  ),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            avgData['title']!,
                            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Color(0xFF94A3B8)),
                          ),
                          const SizedBox(height: 4),
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.baseline,
                            textBaseline: TextBaseline.alphabetic,
                            children: [
                              Text(avgData['value']!, style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w800, color: Colors.white)),
                              const SizedBox(width: 4),
                              Text(avgData['unit']!, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Color(0xFF94A3B8))),
                            ],
                          ),
                        ],
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                        decoration: BoxDecoration(
                          color: const Color(0xFF065F46),
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Text(
                          avgData['trend']!,
                          style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: Color(0xFF34D399)),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),

                // Stroke Risk Bar 卡片
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0xFFE2E8F0)),
                    borderRadius: BorderRadius.circular(20),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.04), blurRadius: 12, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          const Text('Stroke Risk Level', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: Color(0xFF1E293B))),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                            decoration: BoxDecoration(
                              color: const Color(0xFFDCFCE7),
                              border: Border.all(color: const Color(0xFF86EFAC)),
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: const Text('18% LOW RISK', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w800, color: Color(0xFF15803D))),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),

                      LayoutBuilder(
                        builder: (context, constraints) {
                          double fullWidth = constraints.maxWidth;
                          return Stack(
                            children: [
                              Container(
                                height: 10,
                                width: fullWidth,
                                decoration: BoxDecoration(
                                  color: const Color(0xFFF1F5F9),
                                  borderRadius: BorderRadius.circular(10),
                                ),
                              ),
                              Container(
                                height: 10,
                                width: fullWidth * 0.18,
                                decoration: BoxDecoration(
                                  gradient: const LinearGradient(
                                    colors: [Color(0xFF22C55E), Color(0xFF10B981)],
                                  ),
                                  borderRadius: BorderRadius.circular(10),
                                ),
                              ),
                            ],
                          );
                        },
                      ),
                      const SizedBox(height: 10),

                      const Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text('0% Low', style: TextStyle(fontSize: 11, color: Color(0xFF94A3B8), fontWeight: FontWeight.w600)),
                          Text('100% High', style: TextStyle(fontSize: 11, color: Color(0xFF94A3B8), fontWeight: FontWeight.w600)),
                        ],
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 24),

                // Recent Assessments
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('Recent Assessments', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Colors.black)),
                    TextButton(
                      onPressed: () {},
                      child: const Text('View All', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Color(0xFF003C90))),
                    ),
                  ],
                ),
                const SizedBox(height: 8),

                _buildAssessmentCard(
                  date: 'July 12, 2024',
                  time: '• 09:30 AM',
                  riskLabel: 'Low',
                  riskColor: const Color(0xFF004848),
                  probability: '18%',
                ),
                const SizedBox(height: 12),
                _buildAssessmentCard(
                  date: 'July 11, 2024',
                  time: '• 02:15 PM',
                  riskLabel: 'Medium',
                  riskColor: const Color(0xFFEF6C00),
                  probability: '58%',
                ),
                const SizedBox(height: 12),
                _buildAssessmentCard(
                  date: 'July 11, 2024',
                  time: '• 02:15 PM',
                  riskLabel: 'Inconclusive',
                  riskColor: const Color(0xFF434653),
                  probability: '--',
                ),
                const SizedBox(height: 24),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildAssessmentCard({
    required String date,
    required String time,
    required String riskLabel,
    required Color riskColor,
    required String probability,
  }) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        border: Border.all(color: const Color(0xFFE0E0E0)),
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.06),
            blurRadius: 12,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        children: [
          Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(color: const Color(0xFFE9E8E7), borderRadius: BorderRadius.circular(8)),
                child: const Icon(Icons.calendar_today_outlined, color: Color(0xFF434653), size: 20),
              ),
              const SizedBox(width: 12),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(date, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: Colors.black)),
                  const SizedBox(height: 2),
                  Text(time, style: const TextStyle(fontSize: 13, color: Color(0xFF434653))),
                ],
              ),
            ],
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('RISK LEVEL', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w600, color: Color(0xFF737784))),
                    const SizedBox(height: 4),
                    Row(
                      children: [
                        Container(width: 8, height: 8, decoration: BoxDecoration(color: riskColor, shape: BoxShape.circle)),
                        const SizedBox(width: 6),
                        Text(riskLabel, style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: riskColor)),
                      ],
                    ),
                  ],
                ),
              ),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('PROBABILITY', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w600, color: Color(0xFF737784))),
                    const SizedBox(height: 4),
                    Text(probability, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: Colors.black)),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          OutlinedButton(
            style: OutlinedButton.styleFrom(
              minimumSize: const Size(double.infinity, 42),
              side: const BorderSide(color: Color(0xFFC3C6D5)),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
            ),
            onPressed: () {
              Navigator.push(
                context,
                MaterialPageRoute(builder: (context) => const DetailedGaitAnalysisScreen()),
              );
            },
            child: const Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(Icons.visibility_outlined, size: 16, color: Color(0xFF434653)),
                SizedBox(width: 8),
                Text('View Report', style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Color(0xFF434653))),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class LineChartPainter extends CustomPainter {
  final String metric;
  final String timeRange;

  LineChartPainter({required this.metric, required this.timeRange});

  @override
  void paint(Canvas canvas, Size size) {
    const double paddingLeft = 52.0;
    const double paddingBottom = 25.0;
    const double paddingTop = 10.0;
    const double paddingRight = 10.0;

    final double width = size.width - paddingLeft - paddingRight;
    final double height = size.height - paddingBottom - paddingTop;

    final Paint gridPaint = Paint()
      ..color = Colors.grey.shade200
      ..strokeWidth = 1
      ..style = PaintingStyle.stroke;

    final TextPainter textPainter = TextPainter(textDirection: TextDirection.ltr);

    String yTitle = "Speed (m/s)";
    if (metric == 'Cadence') yTitle = "Cadence (steps/min)";
    if (metric == 'Stride Length') yTitle = "Stride (m)";
    if (metric == 'Step Width') yTitle = "Width (m)";

    canvas.save();
    canvas.translate(12, paddingTop + height / 2);
    canvas.rotate(-1.5708);
    textPainter.text = TextSpan(
      text: yTitle,
      style: const TextStyle(color: Color(0xFF121C2A), fontSize: 10, fontWeight: FontWeight.w600),
    );
    textPainter.layout();
    textPainter.paint(canvas, Offset(-textPainter.width / 2, 0));
    canvas.restore();

    List<String> yLabels = ['1.8', '1.6', '1.4', '1.2', '1.0', '0.8', '0.6'];
    double maxVal = 1.8;
    double minVal = 0.6;
    double baselineVal = 1.15;

    if (metric == 'Cadence') {
      yLabels = ['140', '130', '120', '110', '100', '90'];
      maxVal = 140;
      minVal = 90;
      baselineVal = 110;
    } else if (metric == 'Stride Length') {
      yLabels = ['1.0', '0.9', '0.8', '0.7', '0.6', '0.5'];
      maxVal = 1.0;
      minVal = 0.5;
      baselineVal = 0.70;
    } else if (metric == 'Step Width') {
      yLabels = ['0.25', '0.20', '0.15', '0.10', '0.05', '0.00'];
      maxVal = 0.25;
      minVal = 0.0;
      baselineVal = 0.12;
    }

    for (int i = 0; i < yLabels.length; i++) {
      double y = paddingTop + (height / (yLabels.length - 1)) * i;
      textPainter.text = TextSpan(text: yLabels[i], style: const TextStyle(color: Color(0xFF737784), fontSize: 10));
      textPainter.layout();
      textPainter.paint(canvas, Offset(paddingLeft - 26, y - 6));

      canvas.drawLine(Offset(paddingLeft, y), Offset(size.width - paddingRight, y), gridPaint);
    }

    final Paint baselinePaint = Paint()
      ..color = const Color(0xFF737784)
      ..strokeWidth = 1.5
      ..style = PaintingStyle.stroke;

    double baselineY = paddingTop + ((maxVal - baselineVal) / (maxVal - minVal)) * height;
    double dashWidth = 5, dashSpace = 4, startX = paddingLeft;
    while (startX < size.width - paddingRight) {
      canvas.drawLine(Offset(startX, baselineY), Offset(startX + dashWidth, baselineY), baselinePaint);
      startX += dashWidth + dashSpace;
    }

    List<String> xLabels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    List<double> yValues = [1.13, 1.17, 1.11, 1.18, 1.12, 1.15, 1.10];

    if (metric == 'Cadence') {
      yValues = [112, 118, 108, 122, 114, 116, 110];
    } else if (metric == 'Stride Length') {
      yValues = [0.66, 0.69, 0.67, 0.72, 0.68, 0.70, 0.67];
    } else if (metric == 'Step Width') {
      yValues = [0.12, 0.13, 0.11, 0.13, 0.12, 0.12, 0.11];
    }

    if (timeRange == 'Month') {
      xLabels = ['W1', 'W2', 'W3', 'W4'];
      yValues = yValues.take(4).toList();
    } else if (timeRange == 'Year') {
      xLabels = ['Jan', 'Mar', 'May', 'Jul', 'Sep', 'Nov'];
      yValues = [yValues[0], yValues[1], yValues[2], yValues[3], yValues[4], yValues[5]];
    }

    final points = <Offset>[];
    for (int i = 0; i < xLabels.length; i++) {
      double x = paddingLeft + (width / (xLabels.length - 1)) * i;
      textPainter.text = TextSpan(text: xLabels[i], style: const TextStyle(color: Color(0xFF737784), fontSize: 10));
      textPainter.layout();
      textPainter.paint(canvas, Offset(x - (textPainter.width / 2), paddingTop + height + 6));

      double val = yValues[i % yValues.length];
      double normalizedY = (maxVal - val) / (maxVal - minVal);
      points.add(Offset(x, paddingTop + normalizedY * height));
    }

    final linePaint = Paint()
      ..color = const Color(0xFF0F52BA)
      ..strokeWidth = 2
      ..style = PaintingStyle.stroke;

    final path = Path();
    for (int i = 0; i < points.length; i++) {
      if (i == 0) {
        path.moveTo(points[i].dx, points[i].dy);
      } else {
        path.lineTo(points[i].dx, points[i].dy);
      }
    }
    canvas.drawPath(path, linePaint);

    final dotPaint = Paint()..color = const Color(0xFF0F52BA);
    for (var point in points) {
      canvas.drawCircle(point, 3.5, dotPaint);
    }
  }

  @override
  bool shouldRepaint(covariant LineChartPainter oldDelegate) =>
      oldDelegate.metric != metric || oldDelegate.timeRange != timeRange;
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