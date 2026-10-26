import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../api/models.dart';
import '../labels.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets.dart';
import 'home_shell.dart';
import 'rows.dart';

/// Everything the Home tab shows, all from the API.
class HomeData {
  HomeData({
    required this.walks,
    required this.devices,
    required this.alertsToday,
    required this.cadence,
    required this.stride,
    required this.cadenceBaseline,
    required this.days,
  });
  final List<RecordingSummary> walks; // today's, newest first
  final List<Device> devices;
  final List<AlertItem> alertsToday; // for this person
  final Trend cadence; // last 7 days
  final Trend stride;
  final BaselineMetric? cadenceBaseline; // for the view and origin of the latest analysed walk
  final DayAssessments days; // today so far (provisional) and recent final days

  RecordingSummary? get latest => walks.isEmpty ? null : walks.first;
  bool get anySimulated => walks.any((w) => w.isSimulated);
  DailyValue? get cadenceToday => _today(cadence);
  DailyValue? get strideToday => _today(stride);
}

DateTime _midnight() {
  final n = DateTime.now();
  return DateTime(n.year, n.month, n.day);
}

DailyValue? _today(Trend t) {
  final m = _midnight();
  for (final d in t.daily) {
    if (d.date.year == m.year && d.date.month == m.month && d.date.day == m.day) return d;
  }
  return null;
}

Future<HomeData> loadHome(Session session) async {
  final person = session.selected!;
  final midnight = _midnight();
  final recent = session.api.recordings(person.id, limit: 50);
  final devices = session.api.devices(person.id);
  final alerts = session.api.alerts(limit: 50);
  final cadence = session.api.trend(person.id, 'cadence', 7);
  final stride = session.api.trend(person.id, 'stride_time', 7);
  final days = session.api.dayAssessments(person.id, days: 7);
  final walks = [
    for (final r in (await recent).items)
      if (!r.capturedAt.isBefore(midnight)) r,
  ];
  BaselineMetric? base;
  final analysed = walks.where((w) => w.status == 'done' && w.qualityPassed == true && w.view != null).firstOrNull;
  if (analysed != null) {
    final b = await session.api.baseline(person.id, view: analysed.view!, simulated: analysed.isSimulated);
    base = b.metrics.where((m) => m.metric == b.alertMetric).firstOrNull;
  }
  return HomeData(
    walks: walks,
    devices: await devices,
    alertsToday: [
      for (final a in (await alerts).items)
        if (a.elderlyId == person.id && !a.createdAt.isBefore(midnight)) a,
    ],
    cadence: await cadence,
    stride: await stride,
    cadenceBaseline: base,
    days: await days,
  );
}

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    return Scaffold(
      body: SafeArea(
        bottom: false,
        child: Loader<HomeData>(
          load: () => loadHome(session),
          builder: (context, d, reload) => RefreshIndicator(
            onRefresh: reload,
            child: ListView(
              padding: pagePadding,
              children: [
                const _Brand(),
                LargeTitle(
                  'Today',
                  overline: DateFormat('EEEE, d MMMM').format(DateTime.now()),
                  trailing: const PersonAvatar(),
                ),
                if (d.anySimulated) const DemoNote(),
                _Hero(d: d),
                const SectionHeader('Walking'),
                _DayCard(days: d.days),
                const SizedBox(height: 12),
                _CadenceCard(d: d),
                const SizedBox(height: 12),
                _StrideCard(d: d),
                const SizedBox(height: 12),
                _UsualCard(b: d.cadenceBaseline),
                if (d.walks.isNotEmpty) ...[
                  SectionHeader(
                    'Walks today',
                    action: 'See all',
                    onAction: () => HomeShellState.of(context)?.showTab(1),
                  ),
                  Grouped(
                    children: [for (final w in d.walks.take(3)) WalkRow(walk: w, onReturn: reload, showDay: false)],
                  ),
                ],
                const SectionHeader('Camera'),
                Grouped(
                  children: d.devices.isEmpty
                      ? [
                          ListRow(
                            icon: Icons.videocam_off_rounded,
                            iconColor: context.colors.inkMuted,
                            title: 'No camera yet',
                            subtitle: 'Add one in Profile',
                            onTap: () => HomeShellState.of(context)?.showTab(3),
                          ),
                        ]
                      : [for (final dev in d.devices) DeviceRow(device: dev)],
                ),
                const SizedBox(height: 16),
                const SafetyLine(),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _Brand extends StatelessWidget {
  const _Brand();

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(4, 8, 0, 0),
    child: Row(
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: Image.asset('assets/images/logo.png', width: 22, height: 22, semanticLabel: 'GaitSafe AI logo'),
        ),
        const SizedBox(width: 6),
        Text(
          'GaitSafe AI',
          style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: context.colors.primary),
        ),
      ],
    ),
  );
}

/// The one focal point: how many walks today, whether anything needs a look, and the ring of
/// today's gait cycles.
class _Hero extends StatelessWidget {
  const _Hero({required this.d});
  final HomeData d;

  @override
  Widget build(BuildContext context) {
    final col = context.colors;
    final n = d.walks.length;
    final alerts = d.alertsToday.length;
    final latest = d.latest;
    final online = d.devices.where((x) => x.status == 'online').length;
    final statusColor = alerts == 0 ? col.ok : col.flag;
    return Panel(
      padding: const EdgeInsets.all(20),
      onTap: alerts > 0 ? () => HomeShellState.of(context)?.showTab(2) : null,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.baseline,
                      textBaseline: TextBaseline.alphabetic,
                      children: [
                        Text(
                          '$n',
                          style: figures(
                            TextStyle(
                              fontSize: 48,
                              fontWeight: FontWeight.w800,
                              color: col.ink,
                              letterSpacing: -1.5,
                              height: 1,
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        Text(n == 1 ? 'walk today' : 'walks today', style: context.text.titleMedium),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Icon(
                          alerts == 0 ? Icons.check_circle_rounded : Icons.flag_rounded,
                          size: 20,
                          color: statusColor,
                        ),
                        const SizedBox(width: 6),
                        Flexible(
                          child: Text(
                            alerts == 0
                                ? 'No alerts today'
                                : (alerts == 1 ? '1 alert to read' : '$alerts alerts to read'),
                            style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: statusColor),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              CycleRing(cycles: d.cadenceToday?.cycles ?? 0),
            ],
          ),
          const SizedBox(height: 14),
          const Divider(),
          const SizedBox(height: 10),
          Text(
            [
              latest == null ? 'No walk yet today' : 'Last walk ${formatAgo(latest.capturedAt)}',
              d.devices.isEmpty ? 'no camera' : (online > 0 ? 'camera online' : 'camera offline'),
            ].join(', '),
            style: context.text.bodySmall,
          ),
        ],
      ),
    );
  }
}

class _CadenceCard extends StatelessWidget {
  const _CadenceCard({required this.d});
  final HomeData d;

  @override
  Widget build(BuildContext context) {
    final t = d.cadenceToday;
    final points = [
      for (final x in d.cadence.daily)
        if (x.value != null) x.value!,
    ];
    return MetricCard(
      icon: Icons.directions_walk_rounded,
      color: context.colors.walking,
      category: 'Cadence',
      time: 'Today',
      value: t?.value == null ? '—' : t!.value!.toStringAsFixed(0),
      unit: 'steps/min',
      caption: t?.value == null
          ? 'Appears after a usable walk'
          : (t!.reliable ? 'Reliable day, ${t.cycles} gait cycles' : 'Few steps so far, ${t.cycles} gait cycles'),
      footer: points.length < 2 ? null : _Sparkline(values: points, color: context.colors.walking),
      onTap: () => HomeShellState.of(context)?.showTab(1),
    );
  }
}

class _StrideCard extends StatelessWidget {
  const _StrideCard({required this.d});
  final HomeData d;

  @override
  Widget build(BuildContext context) {
    final t = d.strideToday;
    return MetricCard(
      icon: Icons.timer_outlined,
      color: context.colors.walking,
      category: 'Stride time',
      time: 'Today',
      value: t?.value == null ? '—' : t!.value!.toStringAsFixed(2),
      unit: 's',
      caption: 'Time for one full step cycle',
      onTap: () => HomeShellState.of(context)?.showTab(1),
    );
  }
}

class _UsualCard extends StatelessWidget {
  const _UsualCard({required this.b});
  final BaselineMetric? b;

  @override
  Widget build(BuildContext context) {
    final col = context.colors;
    final m = b;
    final changed = m?.status == 'changed';
    const usual = "Compared with the same person's usual cadence";
    final (value, caption) = switch (m?.status) {
      null || 'no_data_today' => ('No usable walk today', usual),
      'building_baseline' => ('Learning the usual', '${m!.baselineDays} of ${m.neededDays} reliable days so far'),
      'within_personal_range' => ('Within the usual range', 'Usual ${formatValue(m!.mean, 'steps/min')}'),
      'changed' => ('Lower than usual', 'Usual ${formatValue(m!.mean, 'steps/min')}'),
      'too_few_cycles_today' => ('Too few steps today', 'Needs 10 gait cycles in a day'),
      _ => (baselineStatusLabel(m!.status), usual),
    };
    return MetricCard(
      icon: Icons.timeline_rounded,
      color: changed ? col.flag : col.baseline,
      category: 'Compared with the usual',
      value: value,
      valueColor: changed ? col.flag : null,
      caption: caption,
      onTap: () => HomeShellState.of(context)?.showTab(1),
    );
  }
}

/// Seven-day line without axes (Apple Health card chart).
class _Sparkline extends StatelessWidget {
  const _Sparkline({required this.values, required this.color});
  final List<double> values;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final lo = values.reduce((a, b) => a < b ? a : b), hi = values.reduce((a, b) => a > b ? a : b);
    final pad = (hi - lo).abs() < 1e-9 ? 1.0 : (hi - lo) * 0.3;
    return ExcludeSemantics(
      child: SizedBox(
        height: 40,
        child: LineChart(
          LineChartData(
            minY: lo - pad,
            maxY: hi + pad,
            gridData: const FlGridData(show: false),
            borderData: FlBorderData(show: false),
            titlesData: const FlTitlesData(show: false),
            lineTouchData: const LineTouchData(enabled: false),
            lineBarsData: [
              LineChartBarData(
                spots: [for (var i = 0; i < values.length; i++) FlSpot(i.toDouble(), values[i])],
                color: color,
                barWidth: 2.5,
                isCurved: true,
                preventCurveOverShooting: true,
                dotData: FlDotData(
                  getDotPainter: (s, _, _, i) =>
                      FlDotCirclePainter(radius: i == values.length - 1 ? 4 : 0, color: color, strokeWidth: 0),
                ),
                belowBarData: BarAreaData(show: true, color: color.withValues(alpha: 0.08)),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The gait model on the whole day's walks pooled (docs/m4-daily-protocol.md). "So far" during the day;
/// only the final check after midnight can send an alert.
class _DayCard extends StatelessWidget {
  const _DayCard({required this.days});
  final DayAssessments days;

  @override
  Widget build(BuildContext context) {
    final col = context.colors;
    // real data first, then the larger pool
    final today = [...days.today]
      ..sort((a, b) => a.simulated != b.simulated ? (a.simulated ? 1 : -1) : b.strides - a.strides);
    final t = today.isEmpty ? null : today.first;
    final last = days.days.where((x) => x.date.isBefore(DateTime.now())).firstOrNull;
    final flagged = t?.outcome == 'flagged';
    final (value, caption) = switch (t?.outcome) {
      null => ('No usable walk yet', "Today's walks are pooled and checked once they add up to 10 strides"),
      'not_assessed' => ('${t!.strides} of 10 strides', "Checked when today's walks add up to 10 strides"),
      'flagged' => ('Flagged so far', 'From ${t!.walks} walks. The final check after midnight decides the alert'),
      _ => ('No flag so far', 'From ${t!.walks} walks. No flag does not mean the walking is normal'),
    };
    return MetricCard(
      icon: flagged ? Icons.flag_rounded : Icons.fact_check_outlined,
      color: flagged ? col.flag : col.baseline,
      category: 'Gait check, whole day',
      time: t == null ? null : (t.simulated ? 'Today, simulated' : 'Today'),
      value: value,
      valueColor: flagged ? col.flag : null,
      caption: caption,
      footer: last == null
          ? null
          : Text(
              'Last final check ${formatDay(last.date)}: ${outcomeLabel(last.outcome)}'
              '${last.simulated ? ' (simulated)' : ''}',
              style: context.text.bodySmall?.copyWith(fontWeight: FontWeight.w600),
            ),
      onTap: () => HomeShellState.of(context)?.showTab(1),
    );
  }
}
