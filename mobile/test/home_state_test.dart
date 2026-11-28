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
}
