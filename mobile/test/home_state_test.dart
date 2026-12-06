// docs/app-issues.md U4 (owner's phone, 22 Nov 2026): Home showed "Camera off" while the board worked, because another
// camera entry of the same person (left over from binding) was offline. Until a camera can be marked "not in use",
// Home is grey only when no camera of the person is online.
import 'package:flutter_test/flutter_test.dart';
import 'package:papa_go/ui/live.dart';
import 'package:papa_go/ui/sample_data.dart';

void main() {
  test('one camera online keeps Home out of "Camera off"', () {
    expect(homeStateFor(red: false, look: false, cameras: ['online', 'offline']), HomeState.green);
  });

  test('every camera offline is "Camera off"', () {
    expect(homeStateFor(red: false, look: false, cameras: ['offline', 'offline']), HomeState.grey);
    expect(homeStateFor(red: false, look: false, cameras: ['offline', 'never_seen']), HomeState.grey);
  });

  test('a camera never seen yet, or none at all, is not "Camera off"', () {
    expect(homeStateFor(red: false, look: false, cameras: ['never_seen']), HomeState.green);
    expect(homeStateFor(red: false, look: false, cameras: const []), HomeState.green);
  });

  test('unread alerts come first', () {
    expect(homeStateFor(red: true, look: true, cameras: ['offline']), HomeState.red);
    expect(homeStateFor(red: false, look: true, cameras: ['offline']), HomeState.yellow);
  });

  // Owner, 6 Dec 2026 ("首页没看见"): after opening the fall alert, Home showed "Camera off" instead. A red alert
  // stays on Home until the family presses "I checked"; reading it is not enough. A yellow one goes once read.
  AlertItem alert(String id, AlertKind kind, {bool unread = false, String group = 'Today'}) =>
      AlertItem(id, 'Possible fall', '02:35', 'text', kind, group, unread: unread);

  test('a read fall alert stays on Home until it is checked', () {
    final fall = alert('f1', AlertKind.check);
    expect(homeBanners([fall], checked: const {}).$1?.id, 'f1');
    expect(homeBanners([fall], checked: const {'f1'}).$1, isNull);
  });

  test('a yellow alert goes from Home once read', () {
    expect(homeBanners([alert('y1', AlertKind.look, unread: true)], checked: const {}).$2?.id, 'y1');
    expect(homeBanners([alert('y1', AlertKind.look)], checked: const {}).$2, isNull);
  });

  test("yesterday's alerts and simulated ones are not on Home", () {
    expect(homeBanners([alert('f1', AlertKind.check, group: 'Yesterday')], checked: const {}).$1, isNull);
    expect(homeBanners([alert('f1', AlertKind.check)], checked: const {}, simulated: const {'f1'}).$1, isNull);
  });
}
