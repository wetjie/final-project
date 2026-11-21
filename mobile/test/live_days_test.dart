// Simulated alerts stay in the inbox but never colour the person's days (the project rules: simulated data is kept apart).
// Found 20 Nov 2026: two simulated push-test alerts turned 19 Nov yellow ("Please take a look").
import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/src/api/models.dart' as api;
import 'package:papa_go/ui/live.dart';
import 'package:papa_go/ui/sample_data.dart';

api.AlertItem alert(String type, String createdAt, {bool simulated = false}) => api.AlertItem.fromJson({
  'id': '$type-$createdAt',
  'elderly_id': 'e1',
  'session_id': null,
  'alert_type': type,
  'message': 'm',
  'is_simulated': simulated,
  'push_status': 'sent',
  'is_read': false,
  'created_at': createdAt,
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
}
