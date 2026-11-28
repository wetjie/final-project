/// The trend chart in the style the owner pointed to (a gold-price app, 23 Nov 2026): value scale on the left with
/// light horizontal lines, the area under the line filled, the first and last date underneath, and a touch shows
/// that point's value and date. Days without walks stay empty (the line breaks there; docs/app-issues.md U14).
library;

import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import 'sample_data.dart';
import 'tokens.dart';

const _line = Color(0xFF8E7BE6);

/// A value scale with round steps (1, 2, 2.5 or 5 x 10^n), about four lines, the data inside it and enough decimals
/// for the step, so no two labels read the same (owner, 23 Nov 2026: "刻度有问题").
({double min, double max, double step, int digits}) niceScale(double lo, double hi) {
  var span = hi - lo;
  if (span.abs() < 1e-9) span = hi.abs() * 0.1 + 1;
  final raw = span / 3;
  final mag = math.pow(10, (math.log(raw) / math.ln10).floor()).toDouble();
  final step = [1.0, 2.0, 2.5, 5.0, 10.0].map((m) => m * mag).firstWhere((s) => s >= raw * 0.999);
  var min = (lo / step).floor() * step;
  var max = (hi / step).ceil() * step;
  if (lo - min < step * 0.2) min -= step; // keep the points off the edges
  if (max - hi < step * 0.2) max += step;
  final text = step.toStringAsFixed(3).replaceFirst(RegExp(r'0+$'), '');
  final digits = text.endsWith('.') ? 0 : text.length - text.indexOf('.') - 1;
  return (min: min, max: max, step: step, digits: digits);
}

class TrendChart extends StatelessWidget {
  const TrendChart(this.series, {super.key, required this.digits, required this.unit, this.height = 200});
  final TrendSeries series;
  final int digits;
  final String unit;
  final double height;

  String _value(double v) => '${v.toStringAsFixed(digits)}${unit.isEmpty ? '' : ' $unit'}';

  String _when(int i) {
    if (i < 0 || i >= series.dates.length) return '';
    final d = dayMonthYear(series.dates[i]);
    return series.weekly ? 'Week of $d' : d;
  }

  @override
  Widget build(BuildContext context) {
    final v = series.values;
    final known = [for (final x in v) ?x];
    if (known.isEmpty) {
      return SizedBox(
        height: height,
        child: Center(
          child: Text('No walks in this period yet.', style: body(13, color: C.muted)),
        ),
      );
    }
    final scale = niceScale(known.reduce((a, b) => a < b ? a : b), known.reduce((a, b) => a > b ? a : b));
    final lo = scale.min, hi = scale.max;
    final first = series.dates.isEmpty ? '' : dayMonthYear(series.dates.first);
    final last = series.dates.isEmpty ? '' : (series.weekly ? 'This week' : 'Today');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SizedBox(
          height: height,
          child: Semantics(
            label:
                'Trend from $first to $last, ${known.length} values between ${_value(known.reduce((a, b) => a < b ? a : b))} '
                'and ${_value(known.reduce((a, b) => a > b ? a : b))}',
            excludeSemantics: true,
            child: LineChart(
              LineChartData(
                minX: 0,
                maxX: (v.length - 1).toDouble(),
                minY: lo,
                maxY: hi,
                clipData: const FlClipData.all(),
                gridData: FlGridData(
                  drawVerticalLine: false,
                  horizontalInterval: scale.step,
                  getDrawingHorizontalLine: (_) => const FlLine(color: Color(0xFFE6E3F2), strokeWidth: 1),
                ),
                borderData: FlBorderData(show: false),
                titlesData: FlTitlesData(
                  topTitles: const AxisTitles(),
                  rightTitles: const AxisTitles(),
                  bottomTitles: const AxisTitles(),
                  leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      reservedSize: 44,
                      interval: scale.step,
                      getTitlesWidget: (value, meta) => SideTitleWidget(
                        meta: meta,
                        child: Text(value.toStringAsFixed(scale.digits), style: body(11, color: C.muted)),
                      ),
                    ),
                  ),
                ),
                lineTouchData: LineTouchData(
                  touchTooltipData: LineTouchTooltipData(
                    getTooltipColor: (_) => C.violet,
                    tooltipBorderRadius: BorderRadius.circular(8),
                    fitInsideHorizontally: true,
                    fitInsideVertically: true,
                    getTooltipItems: (spots) => [
                      for (final s in spots)
                        LineTooltipItem(
                          '${_value(s.y)}\n',
                          const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 14),
                          children: [
                            TextSpan(
                              text: _when(s.x.round()),
                              style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w400, fontSize: 12),
                            ),
                          ],
                        ),
                    ],
                  ),
                ),
                lineBarsData: [
                  LineChartBarData(
                    spots: [
                      for (var i = 0; i < v.length; i++) v[i] == null ? FlSpot.nullSpot : FlSpot(i.toDouble(), v[i]!),
                    ],
                    color: _line,
                    barWidth: 2.5,
                    isCurved: false,
                    dotData: FlDotData(
                      getDotPainter: (_, _, _, _) =>
                          FlDotCirclePainter(radius: 3, color: Colors.white, strokeColor: _line, strokeWidth: 2),
                    ),
                    belowBarData: BarAreaData(
                      show: true,
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [_line.withValues(alpha: 0.35), _line.withValues(alpha: 0.03)],
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 8),
        Padding(
          padding: const EdgeInsets.only(left: 44),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(first, style: body(12, color: C.muted)),
              Text(last, style: body(12, color: C.muted)),
            ],
          ),
        ),
      ],
    );
  }
}
