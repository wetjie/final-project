// docs/app-issues.md U14 (owner's phone, 22 Nov 2026): the trend joined only the days with a value, evenly spaced,
// under sample labels ("4 wk ago ... This wk", "Jan Apr Jul Oct"), so days without walks vanished.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/sample_data.dart';

void main() {
  final today = DateTime(2026, 11, 22, 23, 50); // a Sunday

  test('a week has a slot per day, a gap for days without walks, and real day names', () {
    final s = trendSeries([(DateTime(2026, 11, 22), 104.0), (DateTime(2026, 11, 20), 100.0)], today, 0);
    expect(s.values, [null, null, null, null, 100.0, null, 104.0]);
    expect(s.labels, ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Today']);
  });

  test('a month is 30 days on real dates', () {
    final s = trendSeries([(DateTime(2026, 10, 24), 99.0), (DateTime(2026, 11, 22), 104.0)], today, 1);
    expect(s.values.length, 30);
    expect(s.values.first, 99.0);
    expect(s.values.last, 104.0);
    expect(s.values.where((v) => v != null).length, 2);
    expect(s.labels, ['24 Oct', '3 Nov', '13 Nov', 'Today']);
  });

  test('a year is 52 weekly means with month labels', () {
    final s = trendSeries([
      (DateTime(2026, 11, 22), 104.0),
      (DateTime(2026, 11, 21), 100.0),
      (DateTime(2026, 10, 29), 96.0),
    ], today, 2);
    expect(s.values.length, 52);
    expect(s.values.last, 102.0); // the two days of this week
    expect(s.values.where((v) => v != null).length, 2);
    expect(s.labels.last, 'This wk');
    expect(s.labels.first, 'Nov'); // 51 weeks back is November 2025
  });

  test('values outside the range are left out', () {
    final s = trendSeries([(DateTime(2026, 11, 1), 90.0)], today, 0);
    expect(s.values.every((v) => v == null), isTrue);
  });
}
