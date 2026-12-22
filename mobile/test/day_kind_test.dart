// docs/app-issues.md U33 (29 Nov 2026, owner's phone): Mon 23 Nov had 4 walks, all failed uploads, and both the
// past-days list and Home's Day assessment said "No alert". A day says "No alert" only when a walk was analysed.
import 'package:flutter_test/flutter_test.dart';
import 'package:gaitsafe/ui/home_screen.dart';
import 'package:gaitsafe/ui/live.dart';
import 'package:gaitsafe/ui/sample_data.dart';

const analysed = Walk('09:00', true, WalkTag.asUsual, id: 'a');
const notAnalysed = Walk('09:43', true, WalkTag.noResult, id: 'b', reason: 'Not received');

void main() {
  test('a day with walks but none analysed is too few, not clear', () {
    expect(dayKind('Mon 23 Nov', const {}, {'Mon 23 Nov': [notAnalysed, notAnalysed]}), Day.tooFew);
    expect(dayKind('Mon 23 Nov', const {}, {'Mon 23 Nov': [notAnalysed, analysed]}), Day.clear);
    expect(dayKind('Mon 23 Nov', const {}, const {}), Day.tooFew);
    expect(dayKind('Mon 23 Nov', const {'Mon 23 Nov': Day.look}, {'Mon 23 Nov': [notAnalysed]}), Day.look);
  });

  test("Home's day pill follows that day's result", () {
    expect(assessmentPill(HomeState.green, isToday: false, day: Day.tooFew).$1, 'Too few walks');
    expect(assessmentPill(HomeState.green, isToday: false, day: Day.check).$1, 'Check on him');
    expect(assessmentPill(HomeState.green, isToday: false, day: Day.look).$1, 'Please take a look');
    expect(assessmentPill(HomeState.green, isToday: false, day: Day.clear).$1, 'No alert');
    expect(assessmentPill(HomeState.green, isToday: true, day: Day.tooFew).$1, 'Too few walks');
    expect(assessmentPill(HomeState.red, isToday: true, day: Day.tooFew).$1, 'Check on him');
  });
}
