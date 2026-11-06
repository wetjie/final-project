import 'package:flutter/material.dart';

import 'tokens.dart';

/// Placeholder for the camera snapshot: an empty corridor and a grey figure, never a real picture.
class Snapshot extends StatelessWidget {
  const Snapshot({super.key, required this.height, this.onTap, this.time = '10:42'});
  final double height;
  final VoidCallback? onTap;
  final String time;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: onTap != null,
      label: 'Snapshot from the corridor camera (placeholder picture). Play the recording',
      child: GestureDetector(
        onTap: onTap,
        child: ClipRRect(
          borderRadius: BorderRadius.circular(14),
          child: SizedBox(
            height: height,
            width: double.infinity,
            child: Stack(
              children: [
                const Positioned.fill(child: CustomPaint(painter: Corridor())),
                Positioned(
                  left: 8,
                  top: 8,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                    decoration: BoxDecoration(
                      color: const Color(0x8C121C2A),
                      borderRadius: BorderRadius.circular(999),
                    ),
                    child: Text(time, style: body(11, weight: FontWeight.w600, color: Colors.white)),
                  ),
                ),
                Center(
                  child: Container(
                    width: 52,
                    height: 52,
                    decoration: const BoxDecoration(color: Color(0xEBFFFFFF), shape: BoxShape.circle),
                    child: const Icon(Icons.play_arrow_rounded, size: 30, color: C.violetText),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class Corridor extends CustomPainter {
  const Corridor({this.walk = 0});

  /// 0 to 1: how far along the corridor the grey figure is.
  final double walk;

  @override
  void paint(Canvas canvas, Size size) {
    // slice into the 320 x 150 picture, like the canvas
    final k = size.width / 320 > size.height / 150 ? size.width / 320 : size.height / 150;
    canvas.translate((size.width - 320 * k) / 2, (size.height - 150 * k) / 2);
    canvas.scale(k);
    void poly(List<Offset> p, int c) => canvas.drawPath(Path()..addPolygon(p, true), Paint()..color = Color(c));
    canvas.drawRect(const Rect.fromLTWH(0, 0, 320, 150), Paint()..color = const Color(0xFFE6EAF1));
    poly(const [Offset(0, 0), Offset(110, 40), Offset(110, 105), Offset(0, 150)], 0xFFD5DCE6);
    poly(const [Offset(320, 0), Offset(210, 40), Offset(210, 105), Offset(320, 150)], 0xFFDBE1EA);
    poly(const [Offset(0, 150), Offset(110, 105), Offset(210, 105), Offset(320, 150)], 0xFFBFC9D6);
    canvas.drawRect(const Rect.fromLTWH(110, 40, 100, 65), Paint()..color = const Color(0xFFEEF1F5));
    final s = 1 + walk * 0.5;
    canvas.translate(160 + (walk * 40 - 20) * (1 - walk), 118 + walk * 22);
    canvas.scale(s);
    canvas.translate(-160, -118);
    final fig = Paint()..color = const Color(0xFF7A8798);
    canvas.drawCircle(const Offset(164, 50), 8, fig);
    poly(
      const [
        Offset(154, 62), Offset(172, 60), Offset(180, 94), Offset(172, 96), Offset(169, 84),
        Offset(165, 118), Offset(157, 118), Offset(155, 90), Offset(146, 116), Offset(138, 113), Offset(150, 81),
      ],
      0xFF7A8798,
    );
  }

  @override
  bool shouldRepaint(Corridor old) => old.walk != walk;
}
