import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/src/api/models.dart';
import 'package:papa_go/src/labels.dart';

import 'fixtures.dart';

/// The project's medical-safety rules, checked on every word the app maps from a server code.
void main() {
  final all = <String>[
    aboutResults,
    ...outcomeLabels.values,
    ...outcomeHelp.values,
    ...metricLabels.values,
    ...measurementLabels.values,
    ...measurementHelp.values,
    ...alertTypeLabels.values,
    ...pushStatusLabels.values,
    ...recordingStatusLabels.values,
    ...recordingErrorLabels.values,
    ...deviceStatusLabels.values,
    for (final s in [
      'building_baseline',
      'no_data_today',
      'too_few_cycles_today',
      'within_personal_range',
      'changed',
      'outside_personal_range_info',
    ])
      baselineStatusLabel(s, days: 3, needed: 7),
    for (final s in ['building_baseline', 'within_personal_range', 'changed', 'outside_personal_range_info'])
      baselineShortLabel(s, days: 3, needed: 7),
  ];

  test('no label calls a walk normal, gives a risk score or claims to detect a stroke', () {
    for (final text in all) {
      final t = text.toLowerCase();
      expect(t.contains('risk score'), isFalse, reason: text);
      expect(t.contains('stroke detected'), isFalse, reason: text);
      expect(t.contains('probability'), isFalse, reason: text);
      expect(RegExp(r'\bdiagnos').hasMatch(t), isFalse, reason: text);
      expect(RegExp(r'\bpredict').hasMatch(t), isFalse, reason: text);
      // "normal" only in the explicit negation of the no-flag help text
      if (t.contains('normal')) expect(t, contains('does not mean the walk is normal'), reason: text);
    }
  });

  test('no flag raised is never shown as normal', () {
    expect(outcomeLabel('no_flag_raised'), 'No flag raised');
    expect(outcomeLabel(null), 'Not assessed');
  });

  test('the disclaimer denies diagnosis, prediction and ruling out', () {
    expect(notADiagnosis, contains('does not diagnose, predict or rule out'));
    expect(fastAdvice, contains('999'));
  });

  test('every metric of the engine contract has a label', () {
    // gait_engine/gait_engine/schemas.py METRIC_UNITS
    const engine = [
      'cadence',
      'stride_time',
      'step_time',
      'stance_pct_left',
      'stance_pct_right',
      'swing_time_symmetry_ratio',
      'stance_time_symmetry_ratio',
      'step_time_symmetry_ratio',
      'stride_time_variability',
      'stride_length',
      'step_width',
      'walking_speed',
    ];
    for (final m in engine) {
      expect(metricLabels.containsKey(m), isTrue, reason: m);
      expect(metricOrder, contains(m));
    }
  });

  test('values are formatted with the unit and sensible precision', () {
    expect(formatValue(101.4, 'steps/min'), '101 steps/min');
    expect(formatValue(1.234, 's'), '1.23 s');
    expect(formatValue(0.98, 'ratio'), '0.98');
    expect(formatValue(null, 'm'), '—');
  });

  test('recording JSON parses with metric statuses and assessment', () {
    final r = Recording.fromJson(recordingJson(view: 'front', origin: 'simulated'));
    expect(r.summary.isSimulated, isTrue);
    expect(r.videoStored, isFalse);
    final a = r.analysis!;
    expect(a.view, 'front');
    expect(
      {for (final m in a.metrics) m.name: m.status},
      {'cadence': 'measured', 'stride_length': 'estimated', 'step_width': 'unavailable'},
    );
    expect(a.metrics.first.note, contains('not yet validated'));
    expect(a.assessment!.outcome, 'no_flag_raised');
  });
}
