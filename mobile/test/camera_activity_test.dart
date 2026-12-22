// The supervisor's request (owner, 4 Dec 2026): show what the camera is doing now. The server works it out from
// contact times (backend Device.activity); "recording" is an estimate and says so.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/sample_data.dart';

void main() {
  test('every state the server sends has a plain label', () {
    expect(activityLabel('watching'), 'Watching for walks');
    expect(activityLabel('idle'), 'Idle');
    expect(activityLabel('recording'), 'Recording a walk');
    expect(activityLabel('uploading'), 'Uploading a walk');
    expect(activityLabel('live_picture'), 'Showing the live picture');
    expect(activityLabel('not_responding'), 'Not responding');
    expect(activityLabel('offline'), 'Offline');
    expect(activityLabel('never_seen'), 'Not connected yet');
    expect(activityLabel(null), isNull);
  });

  test('the device carries the activity the server sent', () {
    final d = api.Device.fromJson({
      'id': 'd1', 'name': 'Corridor', 'status': 'online',
      'activity': {'state': 'recording', 'estimated': true, 'note': 'Estimated: ...', 'since': null},
    });
    expect(d.activityState, 'recording');
    expect(d.activityEstimated, isTrue);
  });

  test('an older server without activity still parses', () {
    final d = api.Device.fromJson({'id': 'd1', 'name': 'Corridor', 'status': 'online'});
    expect(d.activityState, isNull);
  });
}
