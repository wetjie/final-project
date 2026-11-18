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

class _ShellState extends State<Shell> with SingleTickerProviderStateMixin {
  int _tab = 0;
  int _prev = 0;
  late final _move = steadyController(const Duration(milliseconds: 280), this)..value = 1;

  void _select(int i) {
    if (i == _tab) return;
    setState(() {
      _prev = _tab;
      _tab = i;
    });
    _move.forward(from: 0);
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
    _move.dispose();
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
        body: KeyedSubtree(
          key: ValueKey(demo.female), // the wording follows the gender given for the elder
          child: Stack(
            children: [
              _tabPage(0, const HomeScreen()),
              _tabPage(1, const AnalysisScreen()),
              _tabPage(2, const NotificationsScreen()),
              _tabPage(3, const ProfileScreen()),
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

  /// All tabs stay alive. The old one fades out as the new one fades in, each moving a touch
  /// in the direction you went.
  Widget _tabPage(int i, Widget page) {
    final on = i == _tab;
    final leaving = i == _prev && !on;
    return Positioned.fill(
      child: IgnorePointer(
        ignoring: !on,
        child: ExcludeSemantics(
          excluding: !on,
          child: AnimatedBuilder(
            animation: _move,
            child: page,
            builder: (context, child) {
              final t = Curves.easeOutCubic.transform(_move.value);
              final shift = _tab > _prev ? 18.0 : -18.0;
              final visible = on || (leaving && t < 1);
              return Visibility(
                visible: visible,
                maintainState: true,
                maintainAnimation: true,
                maintainSize: true,
                child: Opacity(
                  opacity: on ? t : 1 - t,
                  child: Transform.translate(
                    offset: Offset(on ? shift * (1 - t) : -shift * t, 0),
                    child: child,
                  ),
                ),
              );
            },
          ),
        ),
      ),
    );
  }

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
