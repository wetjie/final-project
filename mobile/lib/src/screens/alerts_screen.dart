import 'package:flutter/material.dart';

import '../api/models.dart';
import '../labels.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets.dart';
import 'walk_detail_screen.dart';

/// UC4: the alert inbox as a grouped list with unread dots. It keeps every alert, even when a
/// phone notification was not sent.
class AlertsScreen extends StatefulWidget {
  const AlertsScreen({super.key, this.onChanged});
  final VoidCallback? onChanged;

  @override
  State<AlertsScreen> createState() => _AlertsScreenState();
}

class _AlertsScreenState extends State<AlertsScreen> {
  final List<AlertItem> _items = [];
  int _total = 0, _unread = 0;
  bool _loading = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _reload());
  }

  Future<void> _reload() async {
    _items.clear();
    await _more();
  }

  Future<void> _more() async {
    if (_loading) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final page = await SessionScope.read(context).api.alerts(offset: _items.length);
      _items.addAll(page.items);
      _total = page.total;
      _unread = page.unread ?? 0;
    } catch (e) {
      _error = e;
    }
    if (mounted) setState(() => _loading = false);
  }

  Future<void> _readAll() async {
    try {
      await SessionScope.read(context).api.markAllAlertsRead();
      widget.onChanged?.call();
      await _reload();
    } catch (e) {
      if (mounted) showMessage(context, errorText(e));
    }
  }

  Future<void> _open(AlertItem a) async {
    final session = SessionScope.read(context);
    if (!a.isRead) {
      try {
        await session.api.markAlertRead(a.id);
        widget.onChanged?.call();
      } catch (_) {
        // reading the alert still works; it stays unread on the server
      }
    }
    if (!mounted) return;
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => AlertDetailScreen(alert: a)));
    await _reload();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        bottom: false,
        child: RefreshIndicator(
          onRefresh: _reload,
          child: ListView(
            padding: pagePadding,
            children: [
              LargeTitle(
                'Notifications',
                overline: _unread > 0 ? '$_unread unread' : 'Alerts for your family',
                trailing: _unread > 0 ? TextButton(onPressed: _readAll, child: const Text('Mark all read')) : null,
              ),
              ..._body(context),
              const SizedBox(height: 16),
              const SafetyLine(),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _body(BuildContext context) {
    if (_error != null && _items.isEmpty) return [ErrorPanel(message: errorText(_error!), onRetry: _reload)];
    if (_items.isEmpty && _loading) return [const Center(child: CircularProgressIndicator())];
    if (_items.isEmpty) {
      return const [
        Panel(
          child: EmptyState(
            icon: Icons.notifications_none_rounded,
            title: 'No alerts',
            body:
                'An alert appears when a walk is flagged, when walking pace is clearly lower than usual, '
                'or when a camera stops reporting. No alert does not mean everything is fine.',
          ),
        ),
      ];
    }
    return [
      Grouped(
        children: [
          for (final a in _items) _AlertRow(alert: a, onTap: () => _open(a)),
          if (_items.length < _total)
            ListRow(
              title: 'Show older alerts',
              titleColor: context.colors.primary,
              chevron: false,
              onTap: _loading ? null : _more,
            ),
        ],
      ),
    ];
  }
}

/// (icon, colour) per alert type: a gait alert is amber, a camera alert uses the device colour.
(IconData, Color) _style(BuildContext context, String type) {
  final c = context.colors;
  return switch (type) {
    'device_offline' => (Icons.videocam_off_rounded, c.device),
    'gait_change' => (Icons.trending_down_rounded, c.flag),
    _ => (Icons.flag_rounded, c.flag),
  };
}

bool _isGait(String type) => type != 'device_offline';

String _person(BuildContext context, String? id) {
  for (final e in SessionScope.of(context).elderly) {
    if (e.id == id) return e.fullName;
  }
  return '';
}

String _message(AlertItem a) => a.message.replaceFirst('[Simulated] ', '');

class _AlertRow extends StatelessWidget {
  const _AlertRow({required this.alert, required this.onTap});
  final AlertItem alert;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final a = alert;
    final (icon, color) = _style(context, a.alertType);
    return Semantics(
      label: a.isRead ? null : 'Unread',
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(14, 12, 12, 12),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              IconBadge(icon, color: color),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            alertTypeLabels[a.alertType] ?? a.alertType,
                            style: context.text.bodyLarge?.copyWith(
                              fontWeight: a.isRead ? FontWeight.w400 : FontWeight.w700,
                            ),
                          ),
                        ),
                        Text(
                          formatDay(a.createdAt) == 'Today' ? formatTime(a.createdAt) : formatDay(a.createdAt),
                          style: context.text.bodySmall,
                        ),
                        if (!a.isRead) ...[
                          const SizedBox(width: 6),
                          Container(
                            width: 9,
                            height: 9,
                            decoration: BoxDecoration(color: c.walking, shape: BoxShape.circle),
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 3),
                    Text(_message(a), maxLines: 2, overflow: TextOverflow.ellipsis, style: context.text.bodyMedium),
                    if (a.isSimulated) ...[const SizedBox(height: 6), const SimulatedTag()],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// One alert: what happened, when, for whom, whether a phone notification went out, and a link
/// to the walk. Replaces the prototype's risk score and video.
class AlertDetailScreen extends StatelessWidget {
  const AlertDetailScreen({super.key, required this.alert});
  final AlertItem alert;

  @override
  Widget build(BuildContext context) {
    final a = alert;
    final c = context.colors;
    final (icon, color) = _style(context, a.alertType);
    final who = _person(context, a.elderlyId);
    return SubPage(
      title: 'Alert',
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(4, 0, 4, 0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(formatWhen(a.createdAt), style: context.text.labelMedium),
              const SizedBox(height: 6),
              Row(
                children: [
                  Icon(icon, color: color, size: 28),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Semantics(
                      header: true,
                      child: Text(alertTypeLabels[a.alertType] ?? a.alertType, style: context.text.headlineSmall),
                    ),
                  ),
                ],
              ),
              if (a.isSimulated) ...[const SizedBox(height: 8), const SimulatedTag()],
              const SizedBox(height: 14),
              Text(_message(a), style: context.text.bodyLarge),
            ],
          ),
        ),
        if (_isGait(a.alertType)) ...[const SizedBox(height: 16), const FastAdvice()],
        const SectionHeader('Details'),
        Grouped(
          children: [
            ListRow(icon: Icons.person_rounded, iconColor: c.walking, title: 'Person', value: who.isEmpty ? '—' : who),
            ListRow(icon: Icons.schedule_rounded, iconColor: c.baseline, title: 'Time', value: formatWhen(a.createdAt)),
            ListRow(
              icon: Icons.phone_iphone_rounded,
              iconColor: c.inkMuted,
              title: 'Phone notification',
              subtitle: pushStatusLabels[a.pushStatus] ?? a.pushStatus,
            ),
            if (a.sessionId != null)
              ListRow(
                icon: Icons.directions_walk_rounded,
                iconColor: c.walking,
                title: 'Open the walk',
                titleColor: c.primary,
                onTap: () => Navigator.of(
                  context,
                ).push(MaterialPageRoute(builder: (_) => WalkDetailScreen(recordingId: a.sessionId!))),
              ),
          ],
        ),
        const SizedBox(height: 16),
        const SafetyLine(),
      ],
    );
  }
}
