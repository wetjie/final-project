// Simulated alerts stay in the inbox but never colour the person's days (the project rules: simulated data is kept apart).
// Found 20 Nov 2026: two simulated push-test alerts turned 19 Nov yellow ("Please take a look").
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';

api.AlertItem alert(String type, String createdAt, {bool simulated = false, Map<String, Object?>? details}) =>
    api.AlertItem.fromJson({
      'id': '$type-$createdAt',
      'elderly_id': 'e1',
      'session_id': null,
      'alert_type': type,
      'message': 'm',
      'is_simulated': simulated,
      'push_status': 'sent',
      'is_read': false,
      'created_at': createdAt,
      'details': details,
    });

void main() {
  test('a simulated alert does not colour its day', () {
    expect(dayKindsFrom([alert('gait_change', '2026-11-19T10:00:00Z', simulated: true)]), isEmpty);
    expect(dayKindsFrom([alert('sway_change', '2026-11-19T10:00:00Z', simulated: true)]), isEmpty);
  });

  test('real alerts colour their day; a sway check outranks a walking change', () {
    final kinds = dayKindsFrom([
      alert('gait_change', '2026-11-18T10:00:00Z'),
      alert('gait_change', '2026-11-17T10:00:00Z'),
      alert('sway_change', '2026-11-17T12:00:00Z'),
      alert('device_offline', '2026-11-16T10:00:00Z'),
    ]);
    expect(kinds.values.toList()..sort((a, b) => a.index - b.index), [Day.look, Day.check]);
    expect(kinds.length, 2); // a camera going offline says nothing about the walking
  });

  // Owner, 29 Nov 2026: the day assessment alerts when the model flag and the personal baseline both fire
  // (MODEL_FLAG_ALERTS=with_baseline_change); that day is "take a look". The alert is sent when the day is
  // finalised, after midnight, so it colours the day it is about (details.date), not the day it was sent.
  test('a model day flag colours the assessed day yellow, not the day it was sent', () {
    final kinds = dayKindsFrom([
      alert('gait_pattern_flag', '2026-11-20T16:30:00Z', details: {'date': '2026-11-20', 'view': 'front'}),
    ]);
    expect(kinds, {'Fri 20 Nov': Day.look});
  });

  test('a sway check still outranks a model day flag on the same day', () {
    final kinds = dayKindsFrom([
      alert('sway_change', '2026-11-20T03:00:00Z'),
      alert('gait_pattern_flag', '2026-11-20T16:30:00Z', details: {'date': '2026-11-20'}),
    ]);
    expect(kinds, {'Fri 20 Nov': Day.check});
  });

  test('a simulated model day flag does not colour its day', () {
    final kinds = dayKindsFrom([
      alert('gait_pattern_flag', '2026-11-20T16:30:00Z', simulated: true, details: {'date': '2026-11-20'}),
    ]);
    expect(kinds, isEmpty);
  });
}
