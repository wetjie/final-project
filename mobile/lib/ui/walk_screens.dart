import 'package:flutter/material.dart';

import 'alert_screens.dart';
import 'home_screen.dart';
import 'sample_data.dart';
import 'tokens.dart';
import 'trend_chart.dart';
import 'widgets.dart';

/// A walk's pill: a walk without a result shows why (docs/app-issues.md U22); sample walks keep 'Too short'.
(String, Color, Color) walkTag(Walk w) => switch (w.tag) {
  WalkTag.asUsual => ('Analysed', C.greenInk, C.greenTint),
  WalkTag.noResult => (w.reason ?? 'Too short', C.muted, C.divider),
  WalkTag.bigSway => ('Big sway', C.redInk, C.redTint),
  WalkTag.fall when demo.checked.contains(w.alert) => ('Checked', C.greenInk, C.greenTint),
  WalkTag.fall => ('Possible fall', C.redInk, C.redTint),
};

void openWalk(BuildContext context, Walk w, {String? date}) {
  final on = date ?? demo.todayLabel;
  go(context, w.alert != null ? AlertDetailScreen(demo.alert(w.alert!)) : WalkDetailScreen(w, date: on));
}

class WalksScreen extends StatelessWidget {
  const WalksScreen({super.key, this.date = ''});
  final String date;

  @override
  Widget build(BuildContext context) {
    final date = this.date.isEmpty ? demo.todayLabel : this.date;
    final walks = demo.walksOn(date);
    return SubPage(
      title: 'Walks',
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            DateButton(date: date, onTap: () => showPastDays(context, replace: true, shown: date)),
            Pill('${walks.length} walks', color: const Color(0xFF44474E), bg: C.greyChip),
          ],
        ),
        if (walks.isEmpty)
          CardBox(child: Text('No walks on this day.', style: body(14, color: C.inkSoft)))
        else
          RowsCard(rows: [for (final w in walks) _WalkRow(w, date)]),
      ],
    );
  }
}

class _WalkRow extends StatelessWidget {
  const _WalkRow(this.w, this.date);
  final Walk w;
  final String date;

  @override
  Widget build(BuildContext context) {
    final (tag, ink, tint) = walkTag(w);
    final bg = switch (w.tag) {
      WalkTag.bigSway || WalkTag.fall => C.redTint,
      WalkTag.noResult => C.divider,
      _ => w.towards ? C.tealTint : C.skyTint,
    };
    final fg = switch (w.tag) {
      WalkTag.bigSway || WalkTag.fall => C.redInk,
      WalkTag.noResult => C.muted,
      _ => w.towards ? C.teal : C.link,
    };
    return InkWell(
      onTap: () => openWalk(context, w, date: date),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        child: Row(
          children: [
            IconBox(
              w.towards ? Icons.south_rounded : Icons.north_rounded,
              bg: bg,
              color: fg,
              size: 38,
              round: true,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(w.time, style: head(16)),
                  if (w.direction.isNotEmpty) Text(w.direction, style: body(13, color: C.muted)),
                ],
              ),
            ),
            Pill(tag, color: ink, bg: tint),
            const Icon(Icons.chevron_right_rounded, size: 20, color: C.grey),
          ],
        ),
      ),
    );
  }
}

/// The connected app reads one walk's values from the server first.
class WalkDetailScreen extends StatelessWidget {
  const WalkDetailScreen(this.walk, {super.key, this.date = ''});
  final Walk walk;
  final String date;

  @override
  Widget build(BuildContext context) {
    if (walk.id == null || demo.loadWalk == null) return _build(context, null);
    return FutureBuilder<Map<String, String>>(
      future: demo.loadWalk!(walk.id!),
      builder: (context, snap) => _build(context, snap.data ?? const {}),
    );
  }

  Widget _build(BuildContext context, Map<String, String>? values) {
    final (tag, ink, tint) = walkTag(walk);
    return SubPage(
      title: '${walk.time} walk',
      children: [
        CardBox(
          child: Row(
            children: [
              IconBox(
                walk.towards ? Icons.south_rounded : Icons.north_rounded,
                bg: walk.towards ? C.tealTint : C.skyTint,
                color: walk.towards ? C.teal : C.link,
                size: 44,
                round: true,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      walk.direction.isEmpty ? date : walk.direction,
                      style: body(15, weight: FontWeight.w600),
                    ),
                    if (walk.direction.isNotEmpty)
                      Text(walk.analysed ? '$date, ${walk.strides} strides' : date, style: body(13, color: C.muted)),
                  ],
                ),
              ),
              Pill(tag, color: ink, bg: tint),
            ],
          ),
        ),
        if (walk.tag == WalkTag.noResult)
          CardBox(child: Text(walk.note ?? 'Too short to measure.', style: body(14, color: C.inkSoft)))
        else
          CardBox(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('This walk', style: head(17, weight: FontWeight.w700)),
                const SizedBox(height: 10),
                GridView(
                  gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
                    crossAxisCount: 2,
                    mainAxisSpacing: 10,
                    crossAxisSpacing: 10,
                    mainAxisExtent: MediaQuery.textScalerOf(context).scale(78),
                  ),
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  padding: EdgeInsets.zero,
                  children: [for (final m in walkMetrics) _WalkTile(m, values == null ? m.walk : values[m.name] ?? '–')],
                ),
              ],
            ),
          ),
      ],
    );
  }
}

class _WalkTile extends StatelessWidget {
  const _WalkTile(this.m, this.value);
  final Metric m;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: '${m.name}: what this means',
      child: Tap(
        onTap: () {
          if (value != '–') go(context, MetricScreen(m, value: value));
        },
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
          decoration: BoxDecoration(color: C.tile, borderRadius: BorderRadius.circular(14)),
          child: Stack(
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(m.name, style: body(12, weight: FontWeight.w600, color: C.muted)),
                  FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Text.rich(
                      TextSpan(
                        children: [
                          ...aboutSpans(m), // small and grey (owner, 30 Nov 2026)
                          TextSpan(text: value, style: head(20)),if (m.unit.isNotEmpty) TextSpan(text: ' ${m.unit}', style: body(12, color: C.muted))],
                      ),
                    ),
                  ),
                ],
              ),
              Positioned(
                right: 0,
                top: 0,
                child: Container(
                  width: 20,
                  height: 20,
                  alignment: Alignment.center,
                  decoration: const BoxDecoration(color: C.lilac, shape: BoxShape.circle),
                  child: Text('?', style: body(12, weight: FontWeight.w700, color: C.violetLink)),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class MetricScreen extends StatelessWidget {
  const MetricScreen(this.m, {super.key, required this.value, this.flag = Flag.none});
  final Metric m;
  final String value;
  final Flag flag;

  @override
  Widget build(BuildContext context) {
    final inline = m.kind == MetricKind.estimate || m.kind == MetricKind.notAccurate;
    // no day-by-day chart for the estimates, and no Last 7 days for sway (owner, 7 Dec 2026; docs/app-issues.md U67)
    final noRecent = inline || m.name == sampleSway.name;
    // the value judged against the usual range shown, never a fixed "inside" (docs/app-issues.md U32)
    final flag = this.flag != Flag.none ? this.flag : (m.judge(value) ?? Flag.none);
    final (chip, ink, tint) = switch (m.kind) {
      _ when flag == Flag.low => ('Lower than usual', C.yellowInk, C.yellowTint),
      _ when flag == Flag.high => ('Higher than usual', C.yellowInk, C.yellowTint),
      MetricKind.estimate => ('Estimate', C.link, C.skyTint),
      MetricKind.notAccurate => ('Not accurate', const Color(0xFF6B5A1E), const Color(0xFFF6EED6)),
      MetricKind.leftRight when demo.live => ('1.00 = even', C.link, C.skyTint),
      MetricKind.leftRight => ('Close to even', C.greenInk, C.greenTint),
      MetricKind.stance when demo.live => ('Rough value', C.link, C.skyTint),
      _ when demo.live && isLearning(m.usual) => (notKnownYet, C.greyInk, C.greyTint),
      _ => ('Usual range', C.greenInk, C.greenTint),
    };
    return SubPage(
      title: m.name,
      children: [
        CardBox(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Flexible(
                    child: Text.rich(
                      TextSpan(
                        children: [
                          ...aboutSpans(m), // small and grey (owner, 30 Nov 2026)
                          TextSpan(text: value, style: head(34)),
                          if (m.longUnit.isNotEmpty) TextSpan(text: ' ${m.longUnit}', style: body(14, color: C.muted)),
                        ],
                      ),
                    ),
                  ),
                  Pill(chip, color: ink, bg: tint),
                ],
              ),
              const SizedBox(height: 12),
              if (!inline) ...[
                switch (m.kind) {
                  // the connected app has no band positions: its usual range in words (docs/app-issues.md U18)
                  MetricKind.band when demo.live => Text(say(m.usual), style: body(13, color: C.muted)),
                  MetricKind.band => _Band(m, flag),
                  MetricKind.stance => _Stance(double.parse(value).round()),
                  MetricKind.leftRight => _LeftRight(double.parse(value)),
                  _ => _Week(m),
                },
                const SizedBox(height: 12),
              ],
              Text(
                say(switch (flag) {
                  Flag.low => 'Below his usual range',
                  Flag.high => 'Above his usual range',
                  Flag.none => m.note,
                }),
                style: body(13, color: C.muted),
              ),
            ],
          ),
        ),
        if (!noRecent && (m.series?.length ?? 0) >= 2)
          _Recent(m)
        else if (!noRecent)
          CardBox(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Last 7 days', style: head(17, weight: FontWeight.w700)),
                const SizedBox(height: 10),
                _Week(m),
              ],
            ),
          ),
        CardBox(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _Fact('What it means', say(m.meaning)),
              const SizedBox(height: 12),
              _Fact(say('His usual'), say(m.usual)),
              const SizedBox(height: 12),
              _Fact('How it is measured', say(m.how)),
            ],
          ),
        ),
      ],
    );
  }
}

class _Fact extends StatelessWidget {
  const _Fact(this.title, this.text);
  final String title;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(title, style: body(13, weight: FontWeight.w700)),
        const SizedBox(height: 3),
        Text(text, style: body(14, color: C.inkSoft)),
      ],
    );
  }
}

class _Band extends StatelessWidget {
  const _Band(this.m, this.flag);
  final Metric m;
  final Flag flag;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        LayoutBuilder(
          builder: (context, box) {
            final w = box.maxWidth;
            return SizedBox(
              height: 22,
              child: Stack(
                alignment: Alignment.centerLeft,
                children: [
                  Container(
                    height: 12,
                    decoration: BoxDecoration(color: const Color(0xFFE3ECEF), borderRadius: BorderRadius.circular(6)),
                  ),
                  Positioned(
                    left: w * m.bandStart,
                    width: w * m.bandWidth,
                    height: 12,
                    child: Container(
                      decoration: BoxDecoration(color: const Color(0xFFA9E0D6), borderRadius: BorderRadius.circular(6)),
                    ),
                  ),
                  Positioned(
                    left: w * switch (flag) {
                      Flag.none => m.bandStart + m.bandWidth / 2,
                      Flag.low => m.bandStart * 0.4,
                      Flag.high => m.bandStart + m.bandWidth + (1 - m.bandStart - m.bandWidth) * 0.6,
                    } - 2.5,
                    width: 5,
                    height: 22,
                    child: Container(
                      decoration: BoxDecoration(color: C.violet, borderRadius: BorderRadius.circular(3)),
                    ),
                  ),
                ],
              ),
            );
          },
        ),
        const SizedBox(height: 6),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [Text(m.lowWord, style: body(12, color: C.muted)), Text(m.highWord, style: body(12, color: C.muted))],
        ),
      ],
    );
  }
}

class _Stance extends StatelessWidget {
  const _Stance(this.down);
  final int down;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: Row(
            children: [
              Expanded(flex: down, child: const SizedBox(height: 12, child: ColoredBox(color: Color(0xFFA9E0D6)))),
              Expanded(flex: 100 - down, child: const SizedBox(height: 12, child: ColoredBox(color: Color(0xFFE3ECEF)))),
            ],
          ),
        ),
        const SizedBox(height: 6),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text('Foot down $down%', style: body(12, color: C.muted)),
            Text('Foot in the air ${100 - down}%', style: body(12, color: C.muted)),
          ],
        ),
      ],
    );
  }
}

/// What the left/right timing means, in one sentence. The camera gives only the ratio, so no step times are shown
/// (docs/app-issues.md U38: they used to be made up from a fixed 0.58 s).
class _LeftRight extends StatelessWidget {
  const _LeftRight(this.ratio);
  final double ratio;

  @override
  Widget build(BuildContext context) {
    final longer = ((ratio >= 1 ? ratio : 1 / ratio) - 1) * 100;
    return Text(
      longer < 1
          ? 'His left and right steps take about the same time.'
          : "One side's steps take ${longer.round()} % longer than the other's.",
      style: body(14, weight: FontWeight.w600),
    );
  }
}

/// The connected app's last 7 or 30 days on the chart that follows a finger (docs/app-issues.md U28, U29).
class _Recent extends StatefulWidget {
  const _Recent(this.m);
  final Metric m;

  @override
  State<_Recent> createState() => _RecentState();
}

class _RecentState extends State<_Recent> {
  int _range = 0; // 0 = 7 days, 1 = 30 days

  static int _digits(String s) {
    final i = s.indexOf('.');
    return i < 0 ? 0 : s.length - i - 1;
  }

  @override
  Widget build(BuildContext context) {
    final m = widget.m;
    Widget choice(int i, String text) => Tap(
          onTap: () => setState(() => _range = i),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
            decoration: BoxDecoration(
              color: i == _range ? C.violet : C.lilac,
              borderRadius: BorderRadius.circular(999),
            ),
            child: Text(text,
                style: body(12, weight: FontWeight.w600, color: i == _range ? Colors.white : C.violetLink)),
          ),
        );
    return CardBox(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(_range == 0 ? 'Last 7 days' : 'Last 30 days', style: head(17, weight: FontWeight.w700)),
              ),
              choice(0, '7 days'),
              const SizedBox(width: 6),
              choice(1, '30 days'),
            ],
          ),
          const SizedBox(height: 12),
          TrendChart(
            m.series![_range],
            key: ValueKey(_range),
            digits: _digits(m.average),
            unit: m.longUnit,
            height: 170,
          ),
        ],
      ),
    );
  }
}

class _Week extends StatelessWidget {
  const _Week(this.m);
  final Metric m;

  @override
  Widget build(BuildContext context) {
    final week = m.series?.first; // the connected app: the last 7 real days (docs/app-issues.md U18)
    return Column(
      children: [
        SizedBox(
          height: 56,
          width: double.infinity,
          child: CustomPaint(
            painter: week == null ? Sparkline(m.week) : DatedLine(week.values, week.gridAt),
          ),
        ),
        const SizedBox(height: 6),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            for (final d in week?.labels ?? const ['Sat', 'Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Today'])
              Text(d, style: body(11, color: C.muted)),
          ],
        ),
      ],
    );
  }
}

/// y values are in the canvas's 56 px chart space, top down.
/// A trend on a real time scale (docs/app-issues.md U14): a dot for every slot with a value, a line only between
/// neighbouring slots (a gap where there were no walks) and light vertical lines at the labelled slots.
class DatedLine extends CustomPainter {
  const DatedLine(this.values, this.gridAt, {this.color = const Color(0xFF8E7BE6)});
  final List<double?> values;
  final List<int> gridAt;
  final Color color;

  double x(int i, Size size) => values.length == 1 ? size.width / 2 : 6 + (size.width - 12) * i / (values.length - 1);

  @override
  void paint(Canvas canvas, Size size) {
    final grid = Paint()
      ..color = const Color(0xFFE3E0F2)
      ..strokeWidth = 1;
    for (final i in gridAt) {
      canvas.drawLine(Offset(x(i, size), 0), Offset(x(i, size), size.height), grid);
    }
    final known = [for (final v in values) ?v];
    if (known.isEmpty) return;
    var lo = known.reduce((a, b) => a < b ? a : b), hi = known.reduce((a, b) => a > b ? a : b);
    if (hi - lo < 1e-9) {
      lo -= 1;
      hi += 1;
    }
    double y(double v) => size.height * (0.88 - 0.76 * (v - lo) / (hi - lo));
    final line = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3
      ..strokeCap = StrokeCap.round;
    final dot = Paint()..color = color;
    for (var i = 0; i < values.length; i++) {
      final v = values[i];
      if (v == null) continue;
      if (i > 0 && values[i - 1] != null) {
        canvas.drawLine(Offset(x(i - 1, size), y(values[i - 1]!)), Offset(x(i, size), y(v)), line);
      }
      canvas.drawCircle(Offset(x(i, size), y(v)), 3.5, dot);
    }
  }

  @override
  bool shouldRepaint(DatedLine old) => old.values != values;
}

class Sparkline extends CustomPainter {
  const Sparkline(this.ys, {this.color = const Color(0xFF0E7C70), this.space = 56});
  final List<double> ys;
  final Color color;
  final double space;

  @override
  void paint(Canvas canvas, Size size) {
    final path = Path();
    for (var i = 0; i < ys.length; i++) {
      final x = 6 + (size.width - 12) * i / (ys.length - 1);
      final y = ys[i] / space * size.height;
      i == 0 ? path.moveTo(x, y) : path.lineTo(x, y);
    }
    canvas.drawPath(
      path,
      Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = 3
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
  }

  @override
  bool shouldRepaint(Sparkline old) => old.ys != ys;
}
