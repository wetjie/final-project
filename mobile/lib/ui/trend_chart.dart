/// The trend chart in the style the owner pointed to (a gold-price app, 23 Nov 2026): value scale on the left with
/// light horizontal lines, the area under the line filled, the first and last date underneath, and a touch shows
/// that point's value and date. Days without walks stay empty: the real line breaks there (docs/app-issues.md U14)
/// and a light dashed line bridges the gap (U29). A finger dragged along the chart shows the nearest day's value;
/// only the sideways distance counts, so the dot need not be hit (U29).
library;

import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import 'sample_data.dart';
import 'tokens.dart';
import 'language.dart';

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

/// A scale with room around the line, so a change of a few steps does not look like a jump (owner, 21 Dec 2026:
/// "起伏太大", every trend; docs/app-issues.md U95): at least 30 % of the value (about his own cadence mean +/- 3 SD)
/// and at least twice the distance from the lowest to the highest point, never below zero. Design choices. The points
/// are not changed or smoothed.
({double min, double max, double step, int digits}) calmScale(double lo, double hi) {
  final mid = (lo + hi) / 2, span = math.max(mid.abs() * 0.3, (hi - lo) * 2);
  if (span < 1e-9) return niceScale(lo, hi);
  final raw = span / 4;
  final mag = math.pow(10, (math.log(raw) / math.ln10).floor()).toDouble();
  final step = [1.0, 2.0, 2.5, 5.0, 10.0].map((m) => m * mag).firstWhere((s) => s >= raw * 0.999);
  final digits = niceScale(0, step * 3).digits;
  return (
    min: math.max(lo < 0 ? double.negativeInfinity : 0, ((mid - span / 2) / step).floor() * step),
    max: ((mid + span / 2) / step).ceil() * step,
    step: step,
    digits: digits,
  );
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
    return series.weekly ? tr.weekOf(d) : d;
  }

  @override
  Widget build(BuildContext context) {
    final v = series.values;
    final known = [for (final x in v) ?x];
    if (known.isEmpty) {
      return SizedBox(
        height: height,
        child: Center(
          child: Text(tr.noWalksInThisPeriodYet, style: body(13, color: C.muted)),
        ),
      );
    }
    final scale = calmScale(known.reduce((a, b) => a < b ? a : b), known.reduce((a, b) => a > b ? a : b));
    final lo = scale.min, hi = scale.max;
    final first = series.dates.isEmpty ? '' : dayMonthYear(series.dates.first);
    final last = series.dates.isEmpty ? '' : (series.weekly ? tr.thisWeek : tr.today);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SizedBox(
          height: height,
          child: Semantics(
            label:
                tr.trendFromTo(first, last, known.length, _value(known.reduce((a, b) => a < b ? a : b)), _value(known.reduce((a, b) => a > b ? a : b))),
            excludeSemantics: true,
            child: LineChart(
              LineChartData(
                // half a slot of room each side, so the first and last day are not cut at the edge (U29)
                minX: -0.5,
                maxX: v.length - 0.5,
                minY: lo,
                maxY: hi,
                clipData: const FlClipData.all(),
                gridData: FlGridData(
                  drawVerticalLine: false,
                  horizontalInterval: scale.step,
                  getDrawingHorizontalLine: (_) => const FlLine(color: Color(0xFFE6E3F2), strokeWidth: 1),
                ),
                // the top and bottom scale labels get a line too, so they do not float (docs/app-issues.md U20)
                borderData: FlBorderData(
                  show: true,
                  border: const Border(
                    top: BorderSide(color: Color(0xFFE6E3F2)),
                    bottom: BorderSide(color: Color(0xFFE6E3F2)),
                  ),
                ),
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
                  touchSpotThreshold: double.infinity,
                  distanceCalculator: (touch, spot) => (touch.dx - spot.dx).abs(),
                  getTouchedSpotIndicator: (bar, indexes) => [
                    for (final _ in indexes)
                      bar.dashArray != null
                          ? null
                          : TouchedSpotIndicatorData(
                              const FlLine(color: C.violet, strokeWidth: 1, dashArray: [3, 3]),
                              FlDotData(
                                getDotPainter: (_, _, _, _) => FlDotCirclePainter(
                                    radius: 5, color: _line, strokeColor: Colors.white, strokeWidth: 2),
                              ),
                            ),
                  ],
                  touchTooltipData: LineTouchTooltipData(
                    getTooltipColor: (_) => C.violet,
                    tooltipBorderRadius: BorderRadius.circular(8),
                    fitInsideHorizontally: true,
                    fitInsideVertically: true,
                    getTooltipItems: (spots) => [
                      for (final s in spots)
                        if (s.bar.dashArray != null) null else LineTooltipItem(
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
                  // the gap bridge: only the days with walks, joined, dashed and light; no dots; the area lies under it
                  LineChartBarData(
                    spots: [
                      for (var i = 0; i < v.length; i++)
                        if (v[i] != null) FlSpot(i.toDouble(), v[i]!),
                    ],
                    color: _line.withValues(alpha: 0.45),
                    barWidth: 1.5,
                    dashArray: const [4, 4],
                    dotData: const FlDotData(show: false),
                    // the area lies under this continuous line, not under the broken one: no vertical bands (U20)
                    belowBarData: BarAreaData(
                      show: true,
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [_line.withValues(alpha: 0.30), _line.withValues(alpha: 0.03)],
                      ),
                    ),
                  ),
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
                    belowBarData: BarAreaData(show: false),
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
