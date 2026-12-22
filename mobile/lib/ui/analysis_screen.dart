import 'package:flutter/material.dart';

import 'home_screen.dart';
import 'sample_data.dart';
import 'tokens.dart';
import 'trend_chart.dart';
import 'walk_screens.dart';
import 'widgets.dart';
import 'language.dart';

/// The trend card's pill: the average judged against the usual range shown (docs/app-issues.md U32).
/// Null when the period has no value: no pill over "No walks in this period yet" (docs/app-issues.md U23).
(String, Color, Color)? trendPill(Metric m, String average) =>
    double.tryParse(average.replaceAll('about', '').replaceAll('≈', '').trim()) == null ? null : switch (m.judge(average)) {
  Flag.low => (tr.lowerThanUsual, C.yellowInk, C.yellowTint),
  Flag.high => (tr.higherThanUsual, C.yellowInk, C.yellowTint),
  Flag.none => (tr.usualRange, C.greenInk, C.greenTint),
  null when isLearning(m.usual) => (tr.usualRangeNotKnownYet, C.greyInk, C.greyTint), // says what is not known (U83)
  null when m.usual == tr.thisIsAnEstimateSoIt => (tr.estimate, C.link, C.skyTint),
  null => (tr.usualRange, C.greenInk, C.greenTint), // sample data: the design's range
};

/// A period with fewer than three values says so under its chart, which is nearly empty (docs/app-issues.md U83).
String? fewDaysNote(TrendSeries s) {
  final n = s.values.whereType<double>().length;
  return n > 0 && n < 3 ? tr.fewDaysNote(n) : null;
}

class AnalysisScreen extends StatefulWidget {
  const AnalysisScreen({super.key});

  @override
  State<AnalysisScreen> createState() => _AnalysisScreenState();
}

class _AnalysisScreenState extends State<AnalysisScreen> {
  String _name = sampleCadence.name;
  int _range = 0;
  bool _yearFailed = false;

  @override
  Widget build(BuildContext context) {
    // the trends arrive after the rest, the year only when asked for (lib/ui/live.dart)
    return ListenableBuilder(
      listenable: demo,
      builder: (context, _) => AppPage(
        children: [
          Text(tr.analysis, style: head(26, color: C.violet)),
          // nobody added yet: nothing to chart or count (docs/app-issues.md U61, U62)
          if (demo.needsPerson)
            CardBox(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(tr.noWalksYet, style: head(17, weight: FontWeight.w700)),
                  const SizedBox(height: 6),
                  Text(tr.trendsAppearHereOnceTheCamera, style: body(14, color: C.inkSoft)),
                ],
              ),
            )
          else ...[
            _trend(),
            _month(),
            _recent(),
          ],
        ],
      ),
    );
  }

  /// The connected app fetches the whole year only for the Year chart.
  bool get _waitYear => _range == 2 && !demo.yearReady;

  /// The connected app before its trends are in: a line of text, never a sample chart (docs/app-issues.md U98).
  bool _waitTrends(Metric m) => demo.live && m.series == null;

  void _askYear() {
    final load = demo.loadYear;
    if (load == null || _yearFailed) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      load().catchError((Object _) {
        if (mounted) setState(() => _yearFailed = true);
      });
    });
  }

  Widget _trend() {
    // read each time: the values arrive after this page is built
    final m = trendMetrics.firstWhere((x) => x.name == _name, orElse: () => cadence);
    // the sample build uses a different cut of the same placeholder line per range
    final points =
        m.ranges?[_range].$1 ??
        (_range == 0 ? m.week : [...m.week, ...m.week.reversed].take(_range == 1 ? 10 : 12).toList());
    final waitTrends = _waitTrends(m);
    if (_waitYear && !waitTrends) _askYear();
    final average = _waitYear ? '–' : m.ranges?[_range].$2 ?? m.average;
    final series = m.series?[_range]; // the connected app: real dates (docs/app-issues.md U14)
    return CardBox(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(tr.trend, style: head(17, weight: FontWeight.w700)),
              Tap(
                onTap: _pick,
                child: Container(
                  height: 32,
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  decoration: BoxDecoration(gradient: navGradient, borderRadius: BorderRadius.circular(999)),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        m.label,
                        style: body(13, weight: FontWeight.w600, color: C.violetText),
                      ),
                      const SizedBox(width: 4),
                      const Icon(Icons.keyboard_arrow_down_rounded, size: 16, color: C.violetText),
                    ],
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Container(
            height: 38,
            padding: const EdgeInsets.all(3),
            decoration: BoxDecoration(color: const Color(0xFFEEEAF9), borderRadius: BorderRadius.circular(12)),
            child: Stack(
              children: [
                // the white pill slides between the three choices
                AnimatedAlign(
                  alignment: Alignment(-1.0 + _range, 0),
                  duration: const Duration(milliseconds: 240),
                  curve: Curves.easeOutCubic,
                  child: FractionallySizedBox(
                    widthFactor: 1 / 3,
                    heightFactor: 1,
                    child: DecoratedBox(
                      decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(9)),
                    ),
                  ),
                ),
                Row(
                  children: [
                    for (final (i, r) in [tr.week, tr.month, tr.year].indexed)
                      Expanded(
                        child: GestureDetector(
                          behavior: HitTestBehavior.opaque,
                          onTap: () => setState(() {
                            _range = i;
                            _yearFailed = false; // tapping Year again tries again
                          }),
                          child: Center(
                            child: Text(
                              r,
                              style: body(
                                13,
                                weight: i == _range ? FontWeight.w700 : FontWeight.w500,
                                color: i == _range ? C.violetText : C.muted,
                              ),
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: Text.rich(
                  TextSpan(
                        children: [
                          ...aboutSpans(m), // small and grey (owner, 30 Nov 2026)
                          TextSpan(text: '$average ', style: head(28)),
                      TextSpan(
                        text: tr.unitAverage(m.pickerUnitText.split(RegExp('[,，]')).first),
                        style: body(13, color: C.muted),
                      ),
                    ],
                  ),
                ),
              ),
              if (m.kind == MetricKind.notAccurate)
                Pill(tr.notAccurate, color: Color(0xFF6B5A1E), bg: Color(0xFFF6EED6))
              else if (trendPill(m, average) case (final label, final ink, final tint))
                Pill(label, color: ink, bg: tint),
            ],
          ),
          const SizedBox(height: 12),
          // the connected app: the chart the owner asked for (scale, filled area, touch for value and date)
          if (waitTrends)
            SizedBox(
              height: 200,
              child: Center(
                child: Text(
                  demo.trendsFailed ? tr.couldNotLoadTheTrendsPull : tr.loadingTheTrends,
                  textAlign: TextAlign.center,
                  style: body(13, color: C.muted),
                ),
              ),
            )
          else if (series != null && _waitYear)
            SizedBox(
              height: 200,
              child: Center(
                child: Text(
                  _yearFailed ? tr.couldNotLoadTheYearTap : tr.loadingTheYear,
                  style: body(13, color: C.muted),
                ),
              ),
            )
          else if (series != null) ...[
            TrendChart(
              series,
              key: ValueKey('${m.name} $_range'),
              digits: _digits(m.average),
              unit: m.longUnitText,
            ),
            if (fewDaysNote(series) case final note?)
              Padding(padding: const EdgeInsets.only(top: 6), child: Text(note, style: body(12, color: C.muted))),
            // no Details here: it opened the day chosen on Home, not the trend (docs/app-issues.md U56)
          ] else ...[
            Tap(
              onTap: () {
                if (m.today != '–') go(context, MetricScreen(m, value: m.today));
              },
              child: SizedBox(
                height: 120,
                width: double.infinity,
                child: AnimatedSwitcher(
                  duration: const Duration(milliseconds: 280),
                  child: CustomPaint(
                    key: ValueKey('${m.name} $_range'),
                    size: Size.infinite,
                    painter: series == null
                        ? Sparkline(points, color: const Color(0xFF8E7BE6))
                        : DatedLine(series.values, series.gridAt),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 6),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                for (final t
                    in series?.labels ??
                        const [
                          ['Sat', 'Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Today'],
                          ['4 wk ago', '3 wk', '2 wk', 'This wk'],
                          ['Jan', 'Apr', 'Jul', 'Oct'],
                        ][_range])
                  Text(weekdayText(t), style: body(11, color: C.muted)),
              ],
            ),
          ],
        ],
      ),
    );
  }

  /// Decimals of a shown value ("1.20" -> 2), for the chart's scale and touch label.
  int _digits(String shown) {
    final dot = shown.indexOf('.');
    return dot < 0 ? 0 : shown.length - dot - 1;
  }

  void _pick() {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: Colors.white,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(18))),
      builder: (context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(8),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              for (final m in trendMetrics)
                InkWell(
                  borderRadius: BorderRadius.circular(10),
                  onTap: () {
                    setState(() => _name = m.name);
                    Navigator.pop(context);
                  },
                  child: Container(
                    height: 42,
                    padding: const EdgeInsets.symmetric(horizontal: 12),
                    decoration: BoxDecoration(
                      color: m.name == _name ? const Color(0xFFF0ECFC) : null,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            m.label,
                            style: body(14, weight: m.name == _name ? FontWeight.w700 : FontWeight.w500),
                          ),
                        ),
                        Text(m.pickerUnitText, style: body(12, color: C.muted)),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _month() {
    // the newest 30 entries of the day list (live: one per calendar day, today first)
    final n = {for (final d in Day.values) d: 0};
    for (final d in demo.days.take(30)) {
      n[d.day] = n[d.day]! + 1;
    }
    final parts = [
      for (final d in Day.values)
        if (n[d]! > 0) d,
    ];
    return CardBox(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(tr.last30Days, style: head(17, weight: FontWeight.w700)),
          const SizedBox(height: 10),
          Semantics(
            image: true,
            label: say(tr.last30Summary(n[Day.clear]!, n[Day.look]!, n[Day.check]!, n[Day.tooFew]!)),
            child: SizedBox(
              height: 14,
              child: parts.isEmpty
                  ? const _Seg(C.grey, left: true, right: true)
                  : Row(
                      children: [
                        for (var i = 0; i < parts.length; i++) ...[
                          if (i > 0) const SizedBox(width: 3),
                          Expanded(
                            flex: n[parts[i]]!,
                            child: _Seg(dayColor(parts[i]), left: i == 0, right: i == parts.length - 1),
                          ),
                        ],
                      ],
                    ),
            ),
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 12,
            runSpacing: 4,
            children: [
              _key(C.green, '${n[Day.clear]}', tr.nothingFlagged),
              _key(C.yellow, '${n[Day.look]}', tr.takeALook2),
              _key(C.red, '${n[Day.check]}', say(tr.checkOnHim2)),
              _key(C.grey, '${n[Day.tooFew]}', tr.tooFew),
            ],
          ),
        ],
      ),
    );
  }

  Widget _key(Color c, String n, String text) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Container(
        width: 9,
        height: 9,
        decoration: BoxDecoration(color: c, shape: BoxShape.circle),
      ),
      const SizedBox(width: 5),
      Text.rich(
        TextSpan(
          text: n,
          style: body(12, weight: FontWeight.w700),
          children: [
            TextSpan(
              text: ' $text',
              style: body(12, color: C.muted),
            ),
          ],
        ),
      ),
    ],
  );

  Widget _recent() {
    return CardBox(
      padding: const EdgeInsets.fromLTRB(4, 14, 4, 6),
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 6),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(tr.recentDays, style: head(17, weight: FontWeight.w700)),
                ChipBtn(tr.seeAll, onTap: () => go(context, const _AllDays())),
              ],
            ),
          ),
          for (final d in demo.days.skip(1).take(4))
            DayTile(
              d,
              summary: say(d.summary),
              onTap: () => go(context, WalksScreen(date: d.date)),
            ),
        ],
      ),
    );
  }
}

class _Seg extends StatelessWidget {
  const _Seg(this.color, {this.left = false, this.right = false});
  final Color color;
  final bool left;
  final bool right;

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: color,
        borderRadius: BorderRadius.horizontal(
          left: Radius.circular(left ? 7 : 2),
          right: Radius.circular(right ? 7 : 2),
        ),
      ),
    );
  }
}

class _AllDays extends StatelessWidget {
  const _AllDays();

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: tr.days2,
      children: [
        CardBox(
          padding: const EdgeInsets.all(4),
          child: Column(
            children: [
              for (final d in demo.days)
                DayTile(
                  d,
                  summary: say(d.summary),
                  onTap: () => go(context, WalksScreen(date: d.date.replaceFirst('Today, ', ''))),
                ),
            ],
          ),
        ),
      ],
    );
  }
}
