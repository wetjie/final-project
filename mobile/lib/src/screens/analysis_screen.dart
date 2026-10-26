import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../api/models.dart';
import '../labels.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets.dart';
import 'home_shell.dart' show PersonAvatar;
import 'rows.dart';
import 'upload_screen.dart';

/// UC6: one chart card per measurement with the person's own baseline (Apple Health style:
/// the period average big above the chart), then today against the usual, then every walk.
class AnalysisScreen extends StatelessWidget {
  const AnalysisScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const Scaffold(body: SafeArea(bottom: false, child: _AnalysisBody()));
  }
}

class _AnalysisBody extends StatelessWidget {
  const _AnalysisBody();

  @override
  Widget build(BuildContext context) => ListView(
    padding: pagePadding,
    children: const [
      LargeTitle('Analysis', overline: 'Walking over time', trailing: PersonAvatar()),
      _TrendSection(),
      SectionHeader('Daily gait checks'),
      _DaysSection(),
      SectionHeader('Compared with the usual'),
      _BaselineSection(),
      _WalksSection(),
      SizedBox(height: 16),
      SafetyLine(),
    ],
  );
}

// Same set as the trends endpoint accepts (backend/app/daily.py POOLABLE + POINT_ONLY).
const _trendMetrics = metricOrder;
// Metrics the baseline endpoint returns (backend/app/alerts.py ALERT_METRIC + INFO_METRICS).
const _baselineMetrics = {
  'cadence',
  'stride_time',
  'stance_time_symmetry_ratio',
  'swing_time_symmetry_ratio',
  'stride_time_variability',
};

class _TrendData {
  _TrendData(this.trend, this.baselineMean, this.baselineNote);
  final Trend trend;
  final double? baselineMean;
  final String? baselineNote;
}

class _TrendSection extends StatefulWidget {
  const _TrendSection();

  @override
  State<_TrendSection> createState() => _TrendSectionState();
}

class _TrendSectionState extends State<_TrendSection> {
  String _metric = 'cadence';
  int _days = 30;

  Future<_TrendData> _load(Session session) async {
    final id = session.selected!.id;
    final t = await session.api.trend(id, _metric, _days);
    // A baseline exists per view and per real/simulated: draw it only when every point shares one.
    final views = t.points.map((p) => p.view).toSet();
    final sims = t.points.map((p) => p.origin == 'simulated').toSet();
    if (!_baselineMetrics.contains(_metric) || t.points.isEmpty) return _TrendData(t, null, null);
    if (views.length != 1 || sims.length != 1 || views.first == null) {
      return _TrendData(t, null, 'No baseline line: these walks mix views, or real and simulated data.');
    }
    final b = await session.api.baseline(id, view: views.first!, simulated: sims.first);
    final m = b.metrics.where((x) => x.metric == _metric).firstOrNull;
    if (m?.mean == null) {
      return _TrendData(
        t,
        null,
        'The usual range is still being learned: ${m?.baselineDays ?? 0} of ${m?.neededDays ?? 7} reliable days.',
      );
    }
    return _TrendData(t, m!.mean, null);
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final c = context.colors;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Segmented<int>(
          value: _days,
          options: const {7: 'Week', 30: 'Month', 365: 'Year'},
          onChanged: (v) => setState(() => _days = v),
        ),
        const SizedBox(height: 12),
        SizedBox(
          height: 40,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            itemCount: _trendMetrics.length,
            separatorBuilder: (_, _) => const SizedBox(width: 8),
            itemBuilder: (context, i) {
              final m = _trendMetrics[i];
              final on = m == _metric;
              return ChoiceChip(
                label: Text(metricLabel(m)),
                selected: on,
                showCheckmark: false,
                onSelected: (_) => setState(() => _metric = m),
                backgroundColor: c.card,
                selectedColor: c.walking,
                side: BorderSide.none,
                shape: const StadiumBorder(),
                labelStyle: TextStyle(fontWeight: FontWeight.w600, color: on ? Colors.white : c.inkSoft),
              );
            },
          ),
        ),
        const SizedBox(height: 12),
        Loader<_TrendData>(
          reloadKey: '$_metric:$_days',
          load: () => _load(session),
          builder: (context, d, _) => _TrendCard(data: d),
        ),
      ],
    );
  }
}

class _TrendCard extends StatelessWidget {
  const _TrendCard({required this.data});
  final _TrendData data;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final t = data.trend;
    final daily = [
      for (final x in t.daily)
        if (x.value != null) x,
    ];
    final values = daily.isNotEmpty ? daily.map((x) => x.value!).toList() : t.points.map((p) => p.value).toList();
    final avg = values.isEmpty ? null : values.reduce((a, b) => a + b) / values.length;
    final reliable = daily.where((x) => x.reliable).length;
    final period = switch (t.days) {
      7 => 'this week',
      30 => 'this month',
      _ => 'this year',
    };
    return Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.directions_walk_rounded, size: 18, color: c.walking),
              const SizedBox(width: 6),
              Text(
                metricLabel(t.metric),
                style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: c.walking),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text('Average $period', style: context.text.bodySmall),
          Row(
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [
              Text(
                avg == null ? '—' : formatNumber(avg, t.unit),
                style: figures(TextStyle(fontSize: 34, fontWeight: FontWeight.w700, color: c.ink, letterSpacing: -1)),
              ),
              const SizedBox(width: 5),
              Text(
                unitLabels[t.unit] ?? t.unit ?? '',
                style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: c.inkMuted),
              ),
            ],
          ),
          Text(
            daily.isEmpty
                ? '${t.points.length} ${t.points.length == 1 ? 'walk' : 'walks'}'
                : '$reliable reliable ${reliable == 1 ? 'day' : 'days'} of ${daily.length}',
            style: context.text.bodySmall,
          ),
          const SizedBox(height: 16),
          if (values.isEmpty)
            EmptyState(
              icon: Icons.show_chart_rounded,
              title: 'No values in this period',
              body: '${metricLabel(t.metric)} appears once walks that passed the quality checks are analysed.',
            )
          else
            SizedBox(
              height: 200,
              child: _Chart(trend: t, daily: daily.isEmpty ? null : daily, baseline: data.baselineMean),
            ),
          const SizedBox(height: 10),
          if (data.baselineMean != null)
            Row(
              children: [
                Text(
                  '– –',
                  style: TextStyle(color: c.baseline, fontWeight: FontWeight.w800),
                ),
                const SizedBox(width: 6),
                Text(
                  'Usual ${formatValue(data.baselineMean, t.unit)}',
                  style: context.text.bodySmall?.copyWith(color: c.baseline),
                ),
              ],
            ),
          for (final note in [
            ?data.baselineNote,
            if (t.points.any((p) => p.status == 'estimated'))
              'Estimated: one camera cannot measure distances, so these use the height you entered.',
            if (t.points.any((p) => p.view == 'front')) frontViewNote,
            if (t.simulatedPoints > 0) '${t.simulatedPoints} of ${t.points.length} walks are simulated test data.',
          ])
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Text(note, style: context.text.bodySmall),
            ),
        ],
      ),
    );
  }
}

class _Chart extends StatelessWidget {
  const _Chart({required this.trend, this.daily, this.baseline});
  final Trend trend;
  final List<DailyValue>? daily;
  final double? baseline;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final start = DateTime.now().subtract(Duration(days: trend.days));
    double x(DateTime t) => t.difference(start).inMinutes / (24 * 60);
    final spots = daily != null
        ? [for (final d in daily!) FlSpot(x(d.date.add(const Duration(hours: 12))), d.value!)]
        : [for (final p in trend.points) FlSpot(x(p.capturedAt), p.value)];
    final reliable = daily?.map((d) => d.reliable).toList();
    final ys = [...spots.map((s) => s.y), ?baseline];
    final lo = ys.reduce((a, b) => a < b ? a : b), hi = ys.reduce((a, b) => a > b ? a : b);
    final pad = (hi - lo).abs() < 1e-9 ? (hi.abs() * 0.1 + 1) : (hi - lo) * 0.25;
    final summary =
        'Chart of ${metricLabel(trend.metric)}: ${spots.length} values from '
        '${formatValue(lo, trend.unit)} to ${formatValue(hi, trend.unit)}'
        '${baseline == null ? '' : ', usual ${formatValue(baseline, trend.unit)}'}.';
    final dateFormat = trend.days <= 7 ? DateFormat('EEE') : DateFormat('d MMM');

    return Semantics(
      label: summary,
      excludeSemantics: true,
      child: LineChart(
        LineChartData(
          minX: 0,
          maxX: trend.days.toDouble(),
          minY: lo - pad,
          maxY: hi + pad,
          gridData: FlGridData(
            drawVerticalLine: false,
            getDrawingHorizontalLine: (_) => FlLine(color: c.separator, strokeWidth: 0.8, dashArray: [3, 3]),
          ),
          borderData: FlBorderData(show: false),
          extraLinesData: baseline == null
              ? null
              : ExtraLinesData(
                  horizontalLines: [
                    HorizontalLine(y: baseline!, color: c.baseline, strokeWidth: 1.5, dashArray: [6, 4]),
                  ],
                ),
          titlesData: FlTitlesData(
            topTitles: const AxisTitles(),
            leftTitles: const AxisTitles(),
            rightTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 40,
                getTitlesWidget: (v, meta) => v == meta.min || v == meta.max
                    ? const SizedBox.shrink()
                    : SideTitleWidget(
                        meta: meta,
                        child: Text(formatNumber(v, trend.unit), style: figures(context.text.bodySmall)),
                      ),
              ),
            ),
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 26,
                interval: trend.days <= 7 ? 1 : (trend.days / 3).roundToDouble(),
                // fl_chart always labels the end of the axis; skip it when it is off the interval
                getTitlesWidget: (v, meta) => v == meta.max && v % meta.appliedInterval != 0
                    ? const SizedBox.shrink()
                    : SideTitleWidget(
                        meta: meta,
                        fitInside: SideTitleFitInsideData.fromTitleMeta(meta),
                        child: Text(
                          dateFormat.format(start.add(Duration(minutes: (v * 24 * 60).round()))),
                          style: context.text.bodySmall,
                        ),
                      ),
              ),
            ),
          ),
          lineTouchData: LineTouchData(
            touchTooltipData: LineTouchTooltipData(
              getTooltipColor: (_) => c.ink,
              getTooltipItems: (spots) => [
                for (final s in spots)
                  LineTooltipItem(
                    formatValue(s.y, trend.unit),
                    const TextStyle(color: Colors.white, fontWeight: FontWeight.w700),
                  ),
              ],
            ),
          ),
          lineBarsData: [
            LineChartBarData(
              spots: spots,
              barWidth: daily != null ? 2.5 : 0,
              color: c.walking,
              belowBarData: BarAreaData(show: daily != null, color: c.walking.withValues(alpha: 0.07)),
              dotData: FlDotData(
                getDotPainter: (spot, _, _, i) => FlDotCirclePainter(
                  radius: 4,
                  color: (reliable == null || reliable[i]) ? c.walking : c.card,
                  strokeColor: c.walking,
                  strokeWidth: 2,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------- against the usual

class _BaselineSection extends StatefulWidget {
  const _BaselineSection();

  @override
  State<_BaselineSection> createState() => _BaselineSectionState();
}

class _BaselineSectionState extends State<_BaselineSection> {
  String _view = 'side';
  bool _simulated = false;

  /// Start on the view and kind of data (real or simulated) of the latest analysed walk.
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final session = SessionScope.read(context);
      try {
        final page = await session.api.recordings(session.selected!.id, limit: 10);
        final w = page.items.where((r) => r.qualityPassed == true && r.view != null).firstOrNull;
        if (w != null && mounted) {
          setState(() {
            _view = w.view!;
            _simulated = w.isSimulated;
          });
        }
      } catch (_) {
        // keep the defaults; the list shows its own loading errors
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final c = context.colors;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Segmented<String>(
          value: _view,
          options: const {'side': 'Side view', 'front': 'Front view'},
          onChanged: (v) => setState(() => _view = v),
        ),
        const SizedBox(height: 12),
        Loader<BaselineReport>(
          reloadKey: '$_view:$_simulated',
          load: () => session.api.baseline(session.selected!.id, view: _view, simulated: _simulated),
          builder: (context, b, _) => Grouped(
            children: [
              for (final m in b.metrics)
                ListRow(
                  icon: m.metric == b.alertMetric ? Icons.notifications_active_rounded : Icons.info_outline_rounded,
                  iconColor: m.status == 'changed' ? c.flag : c.baseline,
                  title: metricLabel(m.metric),
                  titleColor: m.status == 'changed' ? c.flag : null,
                  subtitle: baselineShortLabel(m.status, days: m.baselineDays, needed: m.neededDays),
                  value: m.today?.value == null ? null : formatValue(m.today!.value, _units[m.metric]),
                ),
              SwitchListTile(
                value: _simulated,
                onChanged: (v) => setState(() => _simulated = v),
                title: Text('Use simulated walks', style: context.text.bodyLarge),
                subtitle: Text('Real and simulated walks are never mixed', style: context.text.bodySmall),
              ),
            ],
          ),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(4, 8, 4, 0),
          child: Text(
            "Each day is compared with this person's own reliable days of the past 4 weeks. "
            'Only cadence can raise an alert (bell icon); the others are information.'
            '${_view == 'front' ? ' $frontViewNote' : ''}',
            style: context.text.bodySmall,
          ),
        ),
      ],
    );
  }
}

const _units = {
  'cadence': 'steps/min',
  'stride_time': 's',
  'stance_time_symmetry_ratio': 'ratio',
  'swing_time_symmetry_ratio': 'ratio',
  'stride_time_variability': '%',
};

// ---------------------------------------------------------------- all walks

class _WalksSection extends StatefulWidget {
  const _WalksSection();

  @override
  State<_WalksSection> createState() => _WalksSectionState();
}

class _WalksSectionState extends State<_WalksSection> {
  static const _pageSize = 10;
  final List<RecordingSummary> _walks = [];
  int _total = 0;
  bool _loading = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _reload());
  }

  Future<void> _reload() async {
    _walks.clear();
    _total = 0;
    await _more();
  }

  Future<void> _more() async {
    final person = SessionScope.read(context).selected;
    if (person == null || _loading) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final page = await SessionScope.read(context).api.recordings(person.id, limit: _pageSize, offset: _walks.length);
      _walks.addAll(page.items);
      _total = page.total;
    } catch (e) {
      _error = e;
    }
    if (mounted) setState(() => _loading = false);
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionHeader(
          'All walks',
          action: 'Upload video',
          onAction: () async {
            final uploaded = await Navigator.of(
              context,
            ).push<bool>(MaterialPageRoute(builder: (_) => const UploadScreen()));
            if (uploaded == true) await _reload();
          },
        ),
        if (_error != null && _walks.isEmpty)
          ErrorPanel(message: errorText(_error!), onRetry: _reload)
        else if (_walks.isEmpty && _loading)
          const Center(child: CircularProgressIndicator())
        else if (_walks.isEmpty)
          const Panel(
            child: EmptyState(
              icon: Icons.directions_walk_rounded,
              title: 'No walks yet',
              body: 'Walks appear here when the camera sends one, or when you upload a walk video.',
            ),
          )
        else
          Grouped(
            children: [
              for (final w in _walks) WalkRow(walk: w, onReturn: _reload),
              if (_walks.length < _total)
                ListRow(
                  title: _loading ? 'Loading…' : 'Show older walks (${_total - _walks.length} more)',
                  titleColor: context.colors.primary,
                  chevron: false,
                  onTap: _loading ? null : _more,
                ),
            ],
          ),
      ],
    );
  }
}

/// Final daily checks (one per day, view and real/simulated): only these can raise a flag alert.
class _DaysSection extends StatelessWidget {
  const _DaysSection();

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final c = context.colors;
    return Loader<DayAssessments>(
      load: () => session.api.dayAssessments(session.selected!.id, days: 30),
      builder: (context, d, _) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (d.days.isEmpty)
            const Panel(
              child: EmptyState(
                icon: Icons.fact_check_outlined,
                title: 'No final checks yet',
                body: "Each day's walks are pooled and checked once, after midnight.",
              ),
            )
          else
            Grouped(
              children: [
                for (final x in d.days)
                  ListRow(
                    icon: x.outcome == 'flagged' ? Icons.flag_rounded : Icons.fact_check_outlined,
                    iconColor: x.outcome == 'flagged' ? c.flag : c.baseline,
                    title: outcomeLabel(x.outcome),
                    titleColor: x.outcome == 'flagged' ? c.flag : null,
                    subtitle: [
                      formatDay(x.date),
                      '${x.view} view',
                      '${x.walks} ${x.walks == 1 ? 'walk' : 'walks'}, ${x.strides} strides',
                      if (x.simulated) 'simulated',
                    ].join(', '),
                    chevron: false,
                    onTap: () => _showDay(context, x),
                  ),
              ],
            ),
          Padding(
            padding: const EdgeInsets.fromLTRB(4, 8, 4, 0),
            child: Text(
              "Short walks are too short to check one by one, so each day's walks are pooled and checked once. "
              'Only this final check can send a flag alert.',
              style: context.text.bodySmall,
            ),
          ),
        ],
      ),
    );
  }

  void _showDay(BuildContext context, DayAssessment x) => showModalBottomSheet<void>(
    context: context,
    showDragHandle: true,
    builder: (context) => SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('${formatDay(x.date)}: ${outcomeLabel(x.outcome)}', style: context.text.titleLarge),
            const SizedBox(height: 8),
            for (final r in x.reasons)
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Text(r, style: context.text.bodyMedium),
              ),
            const SizedBox(height: 6),
            Note(x.disclaimer),
            if (x.outcome == 'flagged') ...[const SizedBox(height: 12), const FastAdvice()],
          ],
        ),
      ),
    ),
  );
}
