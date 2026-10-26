import 'package:flutter/material.dart';

import '../api/models.dart';
import '../labels.dart';
import '../theme.dart';
import '../widgets.dart';
import 'walk_detail_screen.dart';

/// One walk as a grouped-list row: outcome icon, words, time and view.
class WalkRow extends StatelessWidget {
  const WalkRow({super.key, required this.walk, this.onReturn, this.showDay = true});
  final RecordingSummary walk;
  final Future<void> Function()? onReturn;
  final bool showDay;

  @override
  Widget build(BuildContext context) {
    final (_, color, words) = outcomeStyle(
      context,
      status: walk.status,
      outcome: walk.outcome,
      qualityPassed: walk.qualityPassed,
    );
    final details = [
      showDay ? formatWhen(walk.capturedAt) : formatTime(walk.capturedAt),
      if (walk.view != null) walk.view == 'front' ? 'front view' : 'side view',
      if (walk.isSimulated) 'simulated',
    ].join(', ');
    return InkWell(
      onTap: () async {
        await Navigator.of(context).push(MaterialPageRoute(builder: (_) => WalkDetailScreen(recordingId: walk.id)));
        await onReturn?.call();
      },
      child: Padding(
        padding: const EdgeInsets.fromLTRB(14, 10, 12, 10),
        child: Row(
          children: [
            OutcomeIcon(status: walk.status, outcome: walk.outcome, qualityPassed: walk.qualityPassed),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    words,
                    style: context.text.bodyLarge?.copyWith(
                      color: color == context.colors.flag ? context.colors.flag : context.colors.ink,
                      fontWeight: color == context.colors.flag ? FontWeight.w600 : null,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(details, style: context.text.bodySmall),
                ],
              ),
            ),
            Icon(Icons.chevron_right_rounded, color: context.colors.inkMuted.withValues(alpha: 0.7)),
          ],
        ),
      ),
    );
  }
}

/// A camera as a grouped-list row; the status comes from its real contact with the server.
class DeviceRow extends StatelessWidget {
  const DeviceRow({super.key, required this.device, this.onTap});
  final Device device;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final color = switch (device.status) {
      'online' => c.ok,
      'offline' => c.flag,
      _ => c.inkMuted,
    };
    final seen = device.lastSeenAt == null ? 'Never in contact' : 'Last contact ${formatWhen(device.lastSeenAt!)}';
    return ListRow(
      icon: device.status == 'offline' ? Icons.videocam_off_rounded : Icons.videocam_rounded,
      iconColor: c.device,
      title: device.name,
      subtitle: device.isSimulated ? 'Simulated, ${seen[0].toLowerCase()}${seen.substring(1)}' : seen,
      onTap: onTap,
      trailing: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.circle, size: 8, color: color),
          const SizedBox(width: 5),
          Text(
            deviceStatusLabels[device.status] ?? device.status,
            style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: color),
          ),
        ],
      ),
    );
  }
}
