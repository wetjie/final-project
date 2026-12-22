import 'dart:async';

import 'package:flutter/material.dart';

import 'pixel_frames.dart';
import 'shell.dart';
import 'tokens.dart';
import 'widgets.dart';
import 'language.dart';

enum _Phase { run, slow, logo }

/// The figure runs while the percent climbs, stands, and turns into the real logo; then Home.
/// In the connected app the percent must follow the real loading stages.
class LoadingScreen extends StatefulWidget {
  const LoadingScreen({super.key, this.next});
  final WidgetBuilder? next;

  @override
  State<LoadingScreen> createState() => _LoadingScreenState();
}

class _LoadingScreenState extends State<LoadingScreen> with TickerProviderStateMixin {
  late final _logo = steadyController(const Duration(milliseconds: 3000), this);
  late final _loop = steadyController(const Duration(milliseconds: 1500), this)..repeat();
  Timer? _progress;
  Timer? _frames;
  Timer? _wait;
  int _pct = 0;
  int _frame = 0;
  int _tick = 0;
  _Phase _phase = _Phase.run;

  @override
  void initState() {
    super.initState();
    _frames = Timer.periodic(const Duration(milliseconds: 70), (_) {
      _tick++;
      if (_phase == _Phase.run || (_phase == _Phase.slow && _tick.isEven)) {
        setState(() => _frame = (_frame + 1) % 8);
      }
    });
    _progress = Timer.periodic(const Duration(milliseconds: 80), (t) {
      final slow = (_pct > 38 && _pct < 46) || (_pct > 76 && _pct < 84);
      setState(() => _pct = (_pct + (slow ? 1 : 2)).clamp(0, 100));
      if (_pct >= 100) {
        t.cancel();
        setState(() => _phase = _Phase.slow);
        _wait = Timer(const Duration(milliseconds: 700), _showLogo);
      }
    });
  }

  void _showLogo() {
    setState(() => _phase = _Phase.logo);
    _frames?.cancel();
    _logo.forward().whenComplete(_goHome);
  }

  void _goHome() {
    if (!mounted) return;
    Navigator.of(context).pushAndRemoveUntil(
      SoftRoute<void>(widget.next?.call(context) ?? const Shell(), ms: 600, rise: true),
      (_) => false,
    );
  }

  @override
  void dispose() {
    _progress?.cancel();
    _frames?.cancel();
    _wait?.cancel();
    _logo.dispose();
    _loop.dispose();
    super.dispose();
  }

  double _at(double start, double end, [Curve curve = Curves.ease]) =>
      Interval(start, end, curve: curve).transform(_logo.value);

  String get _stage => _pct < 40
      ? tr.connecting
      : _pct < 80
      ? tr.gettingTodaySWalks
      : _pct < 100
      ? tr.almostReady
      : tr.ready;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: PageBg(
        child: Center(
          child: AnimatedBuilder(
            animation: Listenable.merge([_logo, _loop]),
            builder: (context, _) => Column(
              mainAxisSize: MainAxisSize.min,
              children: [_stageBox(), const SizedBox(height: 16), _loader()],
            ),
          ),
        ),
      ),
    );
  }

  Widget _stageBox() {
    final moved = _at(0, 0.3, const Cubic(.25, .8, .3, 1));
    final card = _at(0.1, 0.4);
    final real = _at(0.283, 0.583);
    final pixels = 1 - _at(0.567, 0.733);
    final ring = _at(0.5, 0.933, Curves.easeOut);
    final scale = 1.6 + (1 - 1.6) * moved;
    return SizedBox(
      width: 190,
      height: 190,
      child: Stack(
        clipBehavior: Clip.none,
        children: [
          if (ring > 0 && ring < 1)
            Positioned.fill(
              child: Transform.scale(
                scale: 0.9 + 0.65 * ring,
                child: Container(
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(44),
                    border: Border.all(color: const Color(0xFFA997EE).withValues(alpha: 0.6 * (1 - ring)), width: 3),
                  ),
                ),
              ),
            ),
          Positioned.fill(
            child: Container(
              clipBehavior: Clip.antiAlias,
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: card),
                borderRadius: BorderRadius.circular(40),
                boxShadow: [
                  BoxShadow(color: const Color(0xFF4A3AA0).withValues(alpha: 0.16 * card), blurRadius: 28, offset: const Offset(0, 10)),
                ],
              ),
              child: Opacity(
                opacity: real,
                child: Image.asset('assets/images/logo_full.png', fit: BoxFit.contain, semanticLabel: tr.gaitsafeAiLogo),
              ),
            ),
          ),
          if (_phase != _Phase.logo || _logo.value < 0.1)
            Positioned.fill(
              child: Opacity(
                opacity: 1 - _at(0, 0.1),
                child: CustomPaint(painter: _Ground(_loop.value * 3 % 1)),
              ),
            ),
          Positioned(
            left: 68.9,
            top: 45.5,
            width: 47.7,
            height: 77.2,
            child: Transform(
              alignment: const Alignment(0, 0.88), // 50 % 94 %
              transform: Matrix4.identity()
                ..translateByDouble(0, 24 * (1 - moved), 0, 1)
                ..scaleByDouble(scale, scale, 1, 1),
              child: Opacity(
                opacity: pixels,
                child: CustomPaint(
                  painter: _Pixels(_phase == _Phase.logo ? logoFigure : runFrames[_frame]),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _loader() {
    final done = _at(0, 0.117);
    return Opacity(
      opacity: 1 - done,
      child: Transform.translate(
        offset: Offset(0, 12 * done),
        child: Semantics(
          label: tr.loading,
          value: '$_pct%',
          child: SizedBox(
            width: 270,
            child: Column(
              children: [
                SizedBox(
                  height: 40,
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [for (var i = 0; i < 10; i++) _print(i)],
                  ),
                ),
                const SizedBox(height: 10),
                _bar(),
                const SizedBox(height: 10),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  crossAxisAlignment: CrossAxisAlignment.baseline,
                  textBaseline: TextBaseline.alphabetic,
                  children: [
                    Text(_stage, style: body(13, color: C.violetSoft)),
                    Text('$_pct%', style: head(20, color: C.violetText)),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _print(int i) {
    final on = _pct >= (i + 1) * 10;
    final next = !on && _pct >= i * 10;
    return AnimatedOpacity(
      duration: const Duration(milliseconds: 250),
      opacity: on ? 1 : (next ? 0.45 : 0.14),
      child: AnimatedScale(
        duration: const Duration(milliseconds: 250),
        curve: const Cubic(.3, 1.6, .5, 1),
        scale: on ? 1 : 0.8,
        child: Transform.translate(
          offset: Offset(0, i.isOdd ? -8 : 8),
          child: CustomPaint(
            size: const Size(14, 22),
            painter: _Footprint(i.isOdd ? const Color(0xFF7FA6EE) : const Color(0xFF8E7BE6)),
          ),
        ),
      ),
    );
  }

  Widget _bar() {
    return ClipRRect(
      borderRadius: BorderRadius.circular(5),
      child: Container(
        height: 10,
        color: const Color(0xFFE3DDF6),
        alignment: Alignment.centerLeft,
        child: FractionallySizedBox(
          widthFactor: _pct / 100,
          heightFactor: 1,
          child: ClipRRect(
            borderRadius: BorderRadius.circular(5),
            child: DecoratedBox(
              decoration: const BoxDecoration(
                gradient: LinearGradient(colors: [Color(0xFF8E7BE6), Color(0xFF7FA6EE)]),
              ),
              child: LayoutBuilder(
                builder: (_, box) => Stack(
                  clipBehavior: Clip.hardEdge,
                  children: [
                    Positioned(
                      left: box.maxWidth * (-0.4 + 1.6 * _loop.value),
                      width: box.maxWidth * 0.34,
                      top: 0,
                      bottom: 0,
                      child: const DecoratedBox(
                        decoration: BoxDecoration(
                          gradient: LinearGradient(colors: [Color(0x00FFFFFF), Color(0xA6FFFFFF), Color(0x00FFFFFF)]),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

const pixelColours = {
  'N': Color(0xFF04325E),
  'D': Color(0xFF127990),
  'T': Color(0xFF51ACBD),
  'B': Color(0xFF90A5B7),
  'L': Color(0xFF2B6C9E),
};

class _Pixels extends CustomPainter {
  const _Pixels(this.rows);
  final List<String> rows;

  @override
  void paint(Canvas canvas, Size size) {
    final cell = size.width / 21;
    final p = Paint()..isAntiAlias = false;
    for (var y = 0; y < rows.length; y++) {
      final row = rows[y];
      for (var x = 0; x < row.length; x++) {
        final c = pixelColours[row[x]];
        if (c == null) continue;
        canvas.drawRect(Rect.fromLTWH(x * cell, y * cell, cell + 0.2, cell + 0.2), p..color = c);
      }
    }
  }

  @override
  bool shouldRepaint(_Pixels old) => !identical(old.rows, rows);
}

class _Ground extends CustomPainter {
  const _Ground(this.shift);
  final double shift;

  @override
  void paint(Canvas canvas, Size size) {
    final p = Paint()
      ..color = const Color(0xFFA997EE)
      ..strokeWidth = 4
      ..strokeCap = StrokeCap.round;
    canvas.save();
    canvas.clipRect(const Rect.fromLTWH(8, 140, 174, 20));
    for (double x = 10 - 44 * shift - 44; x < 180; x += 44) {
      canvas.drawLine(Offset(x, 150), Offset(x + 26, 150), p);
    }
    canvas.restore();
  }

  @override
  bool shouldRepaint(_Ground old) => old.shift != shift;
}

class _Footprint extends CustomPainter {
  const _Footprint(this.color);
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 18, size.height / 28);
    final p = Paint()..color = color;
    canvas.drawOval(Rect.fromCenter(center: const Offset(9, 17), width: 13, height: 20), p);
    canvas.drawCircle(const Offset(4, 4), 2.2, p);
    canvas.drawCircle(const Offset(9, 2.6), 2.4, p);
    canvas.drawCircle(const Offset(14, 4), 2.2, p);
  }

  @override
  bool shouldRepaint(_Footprint old) => old.color != color;
}
