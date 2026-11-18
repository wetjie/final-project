import 'dart:async';

import 'package:flutter/material.dart';

import '../session.dart';
import '../theme.dart';
import 'alerts_screen.dart';
import 'analysis_screen.dart';
import 'home_screen.dart';
import 'profile_screen.dart';

/// The prototype's four tabs, with a plain system-style tab bar. The unread-alert count is
/// refreshed every minute while the app is open (there is no push yet, docs/m8-protocol.md).
class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => HomeShellState();
}

class HomeShellState extends State<HomeShell> {
  int _tab = 0;
  int _unread = 0;
  Timer? _timer;

  static HomeShellState? of(BuildContext context) => context.findAncestorStateOfType<HomeShellState>();

  void showTab(int index) {
    setState(() => _tab = index);
    if (index == 2) refreshUnread();
  }

  @override
  void initState() {
    super.initState();
    _opened = SessionScope.read(context).alertOpened..addListener(_showAlerts);
    WidgetsBinding.instance.addPostFrameCallback((_) => refreshUnread());
    _timer = Timer.periodic(const Duration(minutes: 1), (_) => refreshUnread());
  }

  late final ValueNotifier<int> _opened;

  /// A tapped push notification opens the Notifications tab.
  void _showAlerts() {
    if (mounted) showTab(2);
  }

  @override
  void dispose() {
    _opened.removeListener(_showAlerts);
    _timer?.cancel();
    super.dispose();
  }

  Future<void> refreshUnread() async {
    try {
      final page = await SessionScope.read(context).api.alerts(limit: 1);
      if (mounted) setState(() => _unread = page.unread ?? 0);
    } catch (_) {
      // the Notifications tab shows connection errors itself
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final key = '${session.selected?.id}:${session.revision}';
    final c = context.colors;
    return Scaffold(
      body: IndexedStack(
        index: _tab,
        children: [
          HomeScreen(key: ValueKey('home:$key')),
          AnalysisScreen(key: ValueKey('analysis:$key')),
          AlertsScreen(onChanged: refreshUnread),
          const ProfileScreen(),
        ],
      ),
      bottomNavigationBar: DecoratedBox(
        decoration: BoxDecoration(
          border: Border(top: BorderSide(color: c.separator, width: 0.8)),
        ),
        child: NavigationBar(
          selectedIndex: _tab,
          onDestinationSelected: showTab,
          destinations: [
            const NavigationDestination(
              icon: Icon(Icons.home_outlined),
              selectedIcon: Icon(Icons.home_rounded),
              label: 'Home',
            ),
            const NavigationDestination(
              icon: Icon(Icons.insights_outlined),
              selectedIcon: Icon(Icons.insights_rounded),
              label: 'Analysis',
            ),
            NavigationDestination(
              icon: Badge(
                isLabelVisible: _unread > 0,
                label: Text('$_unread'),
                child: const Icon(Icons.notifications_none_rounded),
              ),
              selectedIcon: Badge(
                isLabelVisible: _unread > 0,
                label: Text('$_unread'),
                child: const Icon(Icons.notifications_rounded),
              ),
              label: 'Notifications',
              tooltip: _unread > 0 ? 'Notifications, $_unread unread' : 'Notifications',
            ),
            const NavigationDestination(
              icon: Icon(Icons.person_outline_rounded),
              selectedIcon: Icon(Icons.person_rounded),
              label: 'Profile',
            ),
          ],
        ),
      ),
    );
  }
}

String initials(String name) {
  final parts = name.trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty).toList();
  if (parts.isEmpty) return '?';
  if (parts.length == 1) return parts.first.substring(0, 1).toUpperCase();
  return (parts.first.substring(0, 1) + parts.last.substring(0, 1)).toUpperCase();
}

/// The person shown, as an avatar next to the large title; a menu switches person when the
/// family looks after more than one.
class PersonAvatar extends StatelessWidget {
  const PersonAvatar({super.key});

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final person = session.selected;
    if (person == null) return const SizedBox.shrink();
    final c = context.colors;
    final avatar = CircleAvatar(
      radius: 20,
      backgroundColor: c.tint(c.walking),
      child: Text(
        initials(person.fullName),
        style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: c.walking),
      ),
    );
    if (session.elderly.length < 2) return Semantics(label: person.fullName, child: avatar);
    return PopupMenuButton<String>(
      tooltip: 'Switch person',
      onSelected: session.select,
      itemBuilder: (_) => [
        for (final e in session.elderly)
          CheckedPopupMenuItem(value: e.id, checked: e.id == person.id, child: Text(e.fullName)),
      ],
      child: avatar,
    );
  }
}
