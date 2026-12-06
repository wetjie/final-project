import 'package:flutter/gestures.dart' show DeviceGestureSettings, kTouchSlop;
import 'package:flutter/material.dart';

import 'alert_screens.dart';
import 'analysis_screen.dart';
import 'home_screen.dart';
import 'live.dart';
import 'profile_screens.dart';
import 'sample_data.dart';
import 'tokens.dart';
import 'widgets.dart';

class Shell extends StatefulWidget {
  const Shell({super.key});

  @override
  State<Shell> createState() => _ShellState();
}

class _ShellState extends State<Shell> {
  int _tab = 0;
  final _pages = PageController();

  /// From the bottom bar: a neighbouring tab slides in; one further away is shown at once, so the tabs in between
  /// do not flash past.
  void _select(int i) {
    if (i == _tab) return;
    final far = (i - _tab).abs() > 1;
    setState(() => _tab = i);
    if (far) {
      _pages.jumpToPage(i);
    } else {
      _pages.animateToPage(i, duration: const Duration(milliseconds: 280), curve: Curves.easeOutCubic);
    }
  }

  /// A tapped push notification opens the Notifications tab (live app only).
  void _showAlerts() {
    if (mounted) _select(2);
  }

  @override
  void initState() {
    super.initState();
    live?.session.alertOpened.addListener(_showAlerts);
  }

  @override
  void dispose() {
    live?.session.alertOpened.removeListener(_showAlerts);
    _pages.dispose();
    super.dispose();
  }

  static const _items = [
    (Icons.home_outlined, Icons.home_rounded, 'Home'),
    (Icons.insights_outlined, Icons.insights_rounded, 'Analysis'),
    (Icons.notifications_none_rounded, Icons.notifications_rounded, 'Notifications'),
    (Icons.person_outline_rounded, Icons.person_rounded, 'Profile'),
  ];

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: demo,
      builder: (context, _) => Scaffold(
        // Swipe left/right between the tabs (owner, 20 Nov 2026); every tab stays alive off screen. The swipe needs
        // twice the usual sideways movement before it wins over the page's own vertical scrolling, so a pull-down
        // that starts a little sideways still refreshes (owner: "刷新变得困难"); the pages keep the usual slop.
        body: MediaQuery(
          data: MediaQuery.of(context).copyWith(gestureSettings: DeviceGestureSettings(touchSlop: _slop(context) * 2)),
          child: PageView(
            controller: _pages,
            // Home does not swipe: it got in the way of pull-to-refresh (owner, 7 Dec 2026; docs/app-issues.md U57)
            physics: _tab == 0 ? const NeverScrollableScrollPhysics() : null,
            onPageChanged: (i) => setState(() => _tab = i),
            children: [
              for (final page in const [HomeScreen(), AnalysisScreen(), NotificationsScreen(), ProfileScreen()])
                _KeepAlive(
                  child: MediaQuery(
                    data: MediaQuery.of(context),
                    // the wording follows the gender given for the elder
                    child: KeyedSubtree(key: ValueKey(demo.female), child: page),
                  ),
                ),
            ],
          ),
        ),
        bottomNavigationBar: Container(
          color: Colors.white,
          padding: EdgeInsets.fromLTRB(8, 8, 8, 8 + MediaQuery.paddingOf(context).bottom),
          child: Row(children: [for (var i = 0; i < _items.length; i++) Expanded(child: _item(i))]),
        ),
      ),
    );
  }

  static double _slop(BuildContext context) => MediaQuery.of(context).gestureSettings.touchSlop ?? kTouchSlop;

  Widget _item(int i) {
    final (icon, on, label) = _items[i];
    final selected = i == _tab;
    final colour = selected ? C.violetText : const Color(0xFF434653);
    final badge = i == 2 && demo.unread > 0;
    return Semantics(
      button: true,
      selected: selected,
      child: Tap(
        onTap: () => _select(i),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 240),
          curve: Curves.easeOutCubic,
          margin: const EdgeInsets.symmetric(horizontal: 2),
          padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
          decoration: BoxDecoration(
            gradient: selected ? navGradient : const LinearGradient(colors: [Color(0x00E2D8FB), Color(0x00D8E5FC)]),
            borderRadius: BorderRadius.circular(16),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Stack(
                clipBehavior: Clip.none,
                children: [
                  AnimatedSwitcher(
                    duration: const Duration(milliseconds: 180),
                    child: Icon(selected ? on : icon, key: ValueKey(selected), size: 22, color: colour),
                  ),
                  if (badge)
                    Positioned(
                      right: -1,
                      top: -1,
                      child: Container(
                        width: 9,
                        height: 9,
                        decoration: BoxDecoration(
                          color: const Color(0xFF6A5BD6),
                          shape: BoxShape.circle,
                          border: Border.all(color: Colors.white, width: 1.5),
                        ),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 2),
              FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(
                  label,
                  style: body(11, weight: selected ? FontWeight.w600 : FontWeight.w500, color: colour),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Keeps a tab's state (scroll position, chosen range) while another tab is shown.
class _KeepAlive extends StatefulWidget {
  const _KeepAlive({required this.child});
  final Widget child;

  @override
  State<_KeepAlive> createState() => _KeepAliveState();
}

class _KeepAliveState extends State<_KeepAlive> with AutomaticKeepAliveClientMixin {
  @override
  bool get wantKeepAlive => true;

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return widget.child;
  }
}
