// docs/app-issues.md U22 (owner, 29 Nov 2026: the re-analysed walks still said "Too short"): a walk without a result
// says why (still being analysed, not received in full, could not be analysed, or the quality check's own reason), its
// real view, and no stride count.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/src/api/models.dart' as api;
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';

api.RecordingSummary rec({
  String status = 'done',
  bool? passed,
  String? view,
  int? cycles,
  String? errorCode,
  Map<String, Object?>? issue,
}) => api.RecordingSummary.fromJson({
  'id': 'r1',
  'origin': 'device',
  'status': status,
  'captured_at': '2026-11-29T09:07:00Z',
  'finished_at': null,
  'quality_passed': passed,
  'view': view,
  'cycles_detected': cycles,
  'sway_peak': null,
  'assessment_outcome': null,
  'error_code': errorCode,
  'quality_issue': issue,
});

void main() {
  test('a walk still in the queue says it is being analysed', () {
    final w = walkFrom(rec(status: 'queued'));
    expect(w.tag, WalkTag.noResult);
    expect(w.reason, 'Analysing');
    expect(w.analysed, isFalse);
  });

  test('an upload that never finished says it was not received', () {
    final w = walkFrom(rec(status: 'failed', errorCode: 'upload_incomplete'));
    expect(w.reason, 'Not received');
    expect(w.note, contains('did not send'));
  });

  test('a failed analysis says it could not be analysed', () {
    expect(walkFrom(rec(status: 'failed', errorCode: 'analysis_error')).reason, 'Not analysed');
  });

  test('a failed quality check shows its own reason and the engine message, no view', () {
    final w = walkFrom(
      rec(
        passed: false,
        issue: {'code': 'low_frame_rate', 'message': 'The frame rate is 8.9 fps; at least 10 fps is needed.'},
      ),
    );
    expect(w.reason, 'Choppy video'); // plain words since U82 (18 Dec 2026), was 'Low frame rate'
    expect(w.note, 'The frame rate is 8.9 fps; at least 10 fps is needed.');
    expect(w.direction, '');
  });

  test('only a too_short issue is called too short', () {
    expect(walkFrom(rec(passed: false, issue: {'code': 'too_short', 'message': 'm'})).reason, 'Too short');
    expect(walkFrom(rec(passed: false, issue: {'code': 'unsupported_view', 'message': 'm'})).reason, 'No clear view');
  });

  test('an analysed walk shows its real view and strides', () {
    final w = walkFrom(rec(passed: true, view: 'side', cycles: 9));
    expect(w.tag, WalkTag.asUsual);
    expect(w.analysed, isTrue);
    expect(w.direction, 'Side view');
    expect(w.strides, 9);
  });
}
