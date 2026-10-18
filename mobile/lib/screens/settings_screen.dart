import 'package:flutter/material.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  bool _pushNotifications = true;
  bool _emailReports = false;
  double _thresholdValue = 1;
  String _selectedLanguage = 'English (United States)';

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
          'Settings',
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
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0x4DC3C6D5)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.05), blurRadius: 10, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
                        decoration: const BoxDecoration(
                          border: Border(bottom: BorderSide(color: Color(0xFFE6EEFF))),
                        ),
                        child: const Text('Notifications', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600, color: Color(0xFF121C2A))),
                      ),
                      Padding(
                        padding: const EdgeInsets.all(20.0),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('Push Notifications', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500, color: Color(0xFF121C2A))),
                                  SizedBox(height: 2),
                                  Text('Mobile alerts for gait variance', style: TextStyle(fontSize: 14, color: Color(0xFF434653))),
                                ],
                              ),
                            ),
                            Switch(
                              value: _pushNotifications,
                              activeThumbColor: Colors.white,
                              activeTrackColor: const Color(0xFF003C90),
                              onChanged: (val) => setState(() => _pushNotifications = val),
                            ),
                          ],
                        ),
                      ),
                      const Divider(height: 1, thickness: 1, color: Color(0xFFE6EEFF), indent: 0, endIndent: 0),
                      Padding(
                        padding: const EdgeInsets.all(20.0),
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('Email Reports', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w500, color: Color(0xFF121C2A))),
                                  SizedBox(height: 2),
                                  Text('Weekly activity & risk analysis', style: TextStyle(fontSize: 14, color: Color(0xFF434653))),
                                ],
                              ),
                            ),
                            Switch(
                              value: _emailReports,
                              activeThumbColor: Colors.white,
                              activeTrackColor: const Color(0xFF003C90),
                              inactiveThumbColor: Colors.white,
                              inactiveTrackColor: const Color(0xFFC3C6D5),
                              onChanged: (val) => setState(() => _emailReports = val),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0x4DC3C6D5)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.05), blurRadius: 10, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Alert Threshold', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Color(0xFF121C2A))),
                      const SizedBox(height: 4),
                      const Text('Sensitivity for movement detection.', style: TextStyle(fontSize: 14, color: Color(0xFF434653))),
                      const SizedBox(height: 20),
                      SliderTheme(
                        data: SliderTheme.of(context).copyWith(
                          activeTrackColor: const Color(0xFF003C90),
                          inactiveTrackColor: const Color(0xFFDEE9FC),
                          thumbColor: const Color(0xFF003C90),
                          overlayColor: const Color(0xFF003C90).withValues(alpha: 0.12),
                          trackHeight: 6,
                          thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 8),
                        ),
                        child: Slider(
                          value: _thresholdValue,
                          min: 0,
                          max: 2,
                          divisions: 2,
                          onChanged: (val) => setState(() => _thresholdValue = val),
                        ),
                      ),
                      const SizedBox(height: 4),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Column(
                            children: [
                              Text('Low', style: TextStyle(fontSize: 14, fontWeight: _thresholdValue == 0 ? FontWeight.w700 : FontWeight.w500, color: _thresholdValue == 0 ? const Color(0xFF003C90) : const Color(0xFF121C2A))),
                              const SizedBox(height: 2),
                              const Text('Major only', style: TextStyle(fontSize: 11, color: Color(0xFF434653))),
                            ],
                          ),
                          Column(
                            children: [
                              Text('Medium', style: TextStyle(fontSize: 14, fontWeight: _thresholdValue == 1 ? FontWeight.w700 : FontWeight.w500, color: _thresholdValue == 1 ? const Color(0xFF003C90) : const Color(0xFF121C2A))),
                              const SizedBox(height: 2),
                              const Text('Default', style: TextStyle(fontSize: 11, color: Color(0xFF434653))),
                            ],
                          ),
                          Column(
                            children: [
                              Text('High', style: TextStyle(fontSize: 14, fontWeight: _thresholdValue == 2 ? FontWeight.w700 : FontWeight.w500, color: _thresholdValue == 2 ? const Color(0xFF003C90) : const Color(0xFF121C2A))),
                              const SizedBox(height: 2),
                              const Text('All events', style: TextStyle(fontSize: 11, color: Color(0xFF434653))),
                            ],
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    border: Border.all(color: const Color(0x4DC3C6D5)),
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(color: Colors.black.withValues(alpha: 0.05), blurRadius: 10, offset: const Offset(0, 2)),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Display Language', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Color(0xFF121C2A))),
                      const SizedBox(height: 12),
                      SizedBox(
                        height: 50,
                        child: DropdownButtonFormField<String>(
                          initialValue: _selectedLanguage,
                          isExpanded: true,
                          icon: const Icon(Icons.keyboard_arrow_down, color: Color(0xFF6B7280)),
                          dropdownColor: Colors.white,
                          menuMaxHeight: 200,
                          style: const TextStyle(fontSize: 15, color: Color(0xFF121C2A), fontFamily: 'Inter'),
                          decoration: InputDecoration(
                            filled: true,
                            fillColor: const Color(0xFFEFF4FF),
                            contentPadding: const EdgeInsets.symmetric(vertical: 12, horizontal: 16),
                            enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFFC3C6D5))),
                            focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: const BorderSide(color: Color(0xFF003C90), width: 1.5)),
                          ),
                          items: const [
                            DropdownMenuItem(value: "English (United States)", child: Text("English (United States)")),
                            DropdownMenuItem(value: "Bahasa Melayu", child: Text("Bahasa Melayu")),
                            DropdownMenuItem(value: "Chinese (Simplified)", child: Text("Chinese (Simplified)")),
                          ],
                          onChanged: (val) {
                            if (val != null) setState(() => _selectedLanguage = val);
                          },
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