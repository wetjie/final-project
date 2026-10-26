import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import 'api/api_client.dart';
import 'labels.dart';
import 'theme.dart';

final _day = DateFormat('EEE d MMM');
final _time = DateFormat('h:mm a');

String formatTime(DateTime t) => _time.format(t);

String formatDay(DateTime t) {
  final now = DateTime.now();
  final d = DateTime(t.year, t.month, t.day);
  final today = DateTime(now.year, now.month, now.day);
  if (d == today) return 'Today';
  if (d == today.subtract(const Duration(days: 1))) return 'Yesterday';
  return _day.format(t);
}

String formatWhen(DateTime t) => '${formatDay(t)}, ${formatTime(t)}';

String formatAgo(DateTime t) {
  final d = DateTime.now().difference(t);
  if (d.inMinutes < 1) return 'just now';
  if (d.inMinutes < 60) return '${d.inMinutes} min ago';
  if (d.inHours < 24) return '${d.inHours} h ago';
  return formatDay(t);
}

String errorText(Object e) => e is ApiException ? e.describe() : 'Something went wrong: $e';

const pagePadding = EdgeInsets.fromLTRB(16, 4, 16, 24);

// ---------------------------------------------------------------- page structure

/// Large title at the top of a tab (iOS / Apple Health style), with an optional small subtitle
/// above it and a trailing widget (the person's avatar).
class LargeTitle extends StatelessWidget {
  const LargeTitle(this.title, {super.key, this.overline, this.trailing});
  final String title;
  final String? overline;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, 12, 0, 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (overline != null)
                  Text(overline!, style: context.text.labelMedium?.copyWith(color: context.colors.inkMuted)),
                Semantics(header: true, child: Text(title, style: context.text.displaySmall)),
              ],
            ),
          ),
          ?trailing,
        ],
      ),
    );
  }
}

/// Heading above a group of cards, with an optional action on the right.
class SectionHeader extends StatelessWidget {
  const SectionHeader(this.text, {super.key, this.action, this.onAction});
  final String text;
  final String? action;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, 24, 0, 8),
      child: Row(
        children: [
          Expanded(
            child: Semantics(header: true, child: Text(text, style: context.text.titleLarge)),
          ),
          if (action != null) TextButton(onPressed: onAction, child: Text(action!)),
        ],
      ),
    );
  }
}

/// White card: no border, no shadow, 16 px radius.
class Panel extends StatelessWidget {
  const Panel({super.key, required this.child, this.padding = const EdgeInsets.all(16), this.onTap});
  final Widget child;
  final EdgeInsets padding;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: context.colors.card,
      borderRadius: BorderRadius.circular(16),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(padding: padding, child: child),
      ),
    );
  }
}

/// iOS-style grouped list: rows in one white card, divided by inset lines.
class Grouped extends StatelessWidget {
  const Grouped({super.key, required this.children});
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final rows = <Widget>[];
    for (var i = 0; i < children.length; i++) {
      if (i > 0) rows.add(const Padding(padding: EdgeInsets.only(left: 58), child: Divider()));
      rows.add(children[i]);
    }
    return Material(
      color: context.colors.card,
      borderRadius: BorderRadius.circular(16),
      clipBehavior: Clip.antiAlias,
      child: Column(children: rows),
    );
  }
}

/// Coloured rounded-square icon (Settings / Apple Health style).
class IconBadge extends StatelessWidget {
  const IconBadge(this.icon, {super.key, required this.color, this.size = 30, this.filled = true});
  final IconData icon;
  final Color color;
  final double size;
  final bool filled;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: filled ? color : context.colors.tint(color),
        borderRadius: BorderRadius.circular(size * 0.27),
      ),
      child: Icon(icon, size: size * 0.6, color: filled ? Colors.white : color),
    ),
  );
}

/// One row of a grouped list.
class ListRow extends StatelessWidget {
  const ListRow({
    super.key,
    required this.title,
    this.icon,
    this.iconColor,
    this.subtitle,
    this.value,
    this.trailing,
    this.onTap,
    this.chevron = true,
    this.destructive = false,
    this.titleColor,
  });
  final String title;
  final IconData? icon;
  final Color? iconColor;
  final String? subtitle;
  final String? value;
  final Widget? trailing;
  final VoidCallback? onTap;
  final bool chevron;
  final bool destructive;
  final Color? titleColor;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return InkWell(
      onTap: onTap,
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 52),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(14, 10, 12, 10),
          child: Row(
            children: [
              if (icon != null) ...[IconBadge(icon!, color: iconColor ?? c.walking), const SizedBox(width: 14)],
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: context.text.bodyLarge?.copyWith(
                        color: destructive ? c.urgent : (titleColor ?? c.ink),
                        fontWeight: destructive ? FontWeight.w600 : null,
                      ),
                    ),
                    if (subtitle != null && subtitle!.isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(subtitle!, style: context.text.bodySmall),
                    ],
                  ],
                ),
              ),
              if (value != null) ...[const SizedBox(width: 8), Text(value!, style: figures(context.text.bodyMedium))],
              ?trailing,
              if (chevron && onTap != null) ...[
                const SizedBox(width: 4),
                Icon(Icons.chevron_right_rounded, color: c.inkMuted.withValues(alpha: 0.7)),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// Apple Health summary card: category (icon + name in its colour) and time, then one big
/// value with its unit, then one grey caption.
class MetricCard extends StatelessWidget {
  const MetricCard({
    super.key,
    required this.icon,
    required this.color,
    required this.category,
    required this.value,
    this.unit,
    this.time,
    this.caption,
    this.footer,
    this.onTap,
    this.valueColor,
  });
  final IconData icon;
  final Color color;
  final String category;
  final String value;
  final String? unit;
  final String? time;
  final String? caption;
  final Widget? footer;
  final VoidCallback? onTap;
  final Color? valueColor;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Panel(
      onTap: onTap,
      child: MergeSemantics(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                ExcludeSemantics(child: Icon(icon, size: 18, color: color)),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    category,
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: color),
                  ),
                ),
                if (time != null) Text(time!, style: context.text.bodySmall),
                if (onTap != null)
                  Icon(Icons.chevron_right_rounded, size: 20, color: c.inkMuted.withValues(alpha: 0.7)),
              ],
            ),
            const SizedBox(height: 10),
            Row(
              crossAxisAlignment: CrossAxisAlignment.baseline,
              textBaseline: TextBaseline.alphabetic,
              children: [
                Flexible(
                  child: Text(
                    value,
                    style: figures(
                      TextStyle(
                        fontSize: value.length > 12 ? 20 : 28,
                        fontWeight: FontWeight.w700,
                        color: valueColor ?? c.ink,
                        letterSpacing: -0.5,
                      ),
                    ),
                  ),
                ),
                if (unit != null && unit!.isNotEmpty) ...[
                  const SizedBox(width: 4),
                  Text(
                    unit!,
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: c.inkMuted),
                  ),
                ],
              ],
            ),
            if (caption != null) ...[const SizedBox(height: 4), Text(caption!, style: context.text.bodySmall)],
            if (footer != null) ...[const SizedBox(height: 12), footer!],
          ],
        ),
      ),
    );
  }
}

/// The prototype's ring, used for something real: today's gait cycles against the 10 a reliable
/// daily value needs.
class CycleRing extends StatelessWidget {
  const CycleRing({super.key, required this.cycles, this.needed = 10, this.size = 76});
  final int cycles;
  final int needed;
  final double size;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final done = cycles >= needed;
    return Semantics(
      label: '$cycles of $needed gait cycles today${done ? ', enough for a reliable daily value' : ''}',
      excludeSemantics: true,
      child: SizedBox(
        width: size,
        height: size,
        child: Stack(
          alignment: Alignment.center,
          children: [
            SizedBox(
              width: size,
              height: size,
              child: CircularProgressIndicator(
                value: (cycles / needed).clamp(0, 1).toDouble(),
                strokeWidth: 8,
                strokeCap: StrokeCap.round,
                backgroundColor: c.tint(c.walking),
                valueColor: AlwaysStoppedAnimation(c.walking),
              ),
            ),
            Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  '$cycles',
                  style: figures(TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: c.ink)),
                ),
                Text(
                  'of $needed',
                  style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: c.inkMuted),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------- outcome, tags, notes

/// (icon, colour, words) for a walk, shared by lists, badges and the detail screen.
(IconData, Color, String) outcomeStyle(
  BuildContext context, {
  required String status,
  required String? outcome,
  bool? qualityPassed,
}) {
  final c = context.colors;
  if (status == 'failed') return (Icons.error_outline_rounded, c.quiet, recordingStatusLabels['failed']!);
  if (status != 'done') return (Icons.hourglass_top_rounded, c.walking, recordingStatusLabels[status] ?? status);
  if (qualityPassed == false) return (Icons.videocam_off_rounded, c.quiet, 'Video not usable');
  return switch (outcome) {
    'flagged' => (Icons.flag_rounded, c.flag, outcomeLabel(outcome)),
    'no_flag_raised' => (Icons.check_rounded, c.quiet, outcomeLabel(outcome)),
    _ => (Icons.help_outline_rounded, c.quiet, outcomeLabel(outcome)),
  };
}

/// Outcome as an icon badge for list rows.
class OutcomeIcon extends StatelessWidget {
  const OutcomeIcon({super.key, required this.status, required this.outcome, this.qualityPassed});
  final String status;
  final String? outcome;
  final bool? qualityPassed;

  @override
  Widget build(BuildContext context) {
    final (icon, color, _) = outcomeStyle(context, status: status, outcome: outcome, qualityPassed: qualityPassed);
    final flagged = color == context.colors.flag;
    return IconBadge(icon, color: flagged ? color : context.colors.walking, filled: flagged);
  }
}

/// Small "Simulated" tag (dashed outline + word, never colour alone).
class SimulatedTag extends StatelessWidget {
  const SimulatedTag({super.key});

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Semantics(
      label: 'Simulated data',
      excludeSemantics: true,
      child: CustomPaint(
        painter: _DashedBorder(c.simulated),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
          child: Text(
            'Simulated',
            style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: c.simulated),
          ),
        ),
      ),
    );
  }
}

/// One quiet line when the screen shows simulated data.
class DemoNote extends StatelessWidget {
  const DemoNote({super.key});

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, 0, 4, 8),
      child: Row(
        children: [
          const SimulatedTag(),
          const SizedBox(width: 8),
          Expanded(child: Text('Test data from the mock camera or test clips', style: context.text.bodySmall)),
          Icon(Icons.science_outlined, size: 16, color: c.simulated),
        ],
      ),
    );
  }
}

class _DashedBorder extends CustomPainter {
  _DashedBorder(this.color);
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.2
      ..style = PaintingStyle.stroke;
    final path = Path()..addRRect(RRect.fromRectAndRadius(Offset.zero & size, const Radius.circular(6)));
    for (final m in path.computeMetrics()) {
      for (double d = 0; d < m.length; d += 6) {
        canvas.drawPath(m.extractPath(d, d + 3.5), paint);
      }
    }
  }

  @override
  bool shouldRepaint(_DashedBorder old) => old.color != color;
}

/// Measured / Estimated / Not available: a small symbol and the word.
class MeasurementTag extends StatelessWidget {
  const MeasurementTag(this.status, {super.key});
  final String status;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final (icon, fg) = switch (status) {
      'measured' => (Icons.straighten_rounded, c.device),
      'estimated' => (Icons.change_history_rounded, c.flag),
      _ => (Icons.remove_circle_outline_rounded, c.inkMuted),
    };
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        ExcludeSemantics(child: Icon(icon, size: 13, color: fg)),
        const SizedBox(width: 4),
        Text(
          measurementLabels[status] ?? status,
          style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: fg),
        ),
      ],
    );
  }
}

/// Tinted note with an icon.
class Note extends StatelessWidget {
  const Note(this.text, {super.key, this.icon = Icons.info_outline_rounded, this.tone});
  final String text;
  final IconData icon;
  final Color? tone;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final color = tone ?? c.inkSoft;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: tone == null ? c.fill : c.tint(color), borderRadius: BorderRadius.circular(12)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          ExcludeSemantics(child: Icon(icon, size: 20, color: color)),
          const SizedBox(width: 10),
          Expanded(
            child: Text(text, style: context.text.bodyMedium?.copyWith(color: tone == null ? c.inkSoft : c.ink)),
          ),
        ],
      ),
    );
  }
}

/// The 999 advice: only on flagged walks and gait alerts (and in the About sheet).
class FastAdvice extends StatelessWidget {
  const FastAdvice({super.key});

  @override
  Widget build(BuildContext context) =>
      Note(fastAdvice, icon: Icons.phone_in_talk_rounded, tone: context.colors.urgent);
}

/// One small line at the end of a screen; the full wording is in the About sheet.
class SafetyLine extends StatelessWidget {
  const SafetyLine({super.key});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: TextButton.icon(
        onPressed: () => showAbout(context),
        icon: Icon(Icons.info_outline_rounded, size: 16, color: context.colors.inkMuted),
        label: Text(
          'Awareness only, not a diagnosis',
          style: TextStyle(fontSize: 13, fontWeight: FontWeight.w500, color: context.colors.inkMuted),
        ),
      ),
    );
  }
}

void showAbout(BuildContext context) => showModalBottomSheet<void>(
  context: context,
  showDragHandle: true,
  builder: (context) => SafeArea(
    child: Padding(
      padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('About these results', style: context.text.titleLarge),
          const SizedBox(height: 12),
          Text(notADiagnosis, style: context.text.bodyLarge),
          const SizedBox(height: 10),
          Text(aboutResults, style: context.text.bodyMedium),
          const SizedBox(height: 16),
          const FastAdvice(),
        ],
      ),
    ),
  ),
);

/// Section that opens on tap.
class Expander extends StatelessWidget {
  const Expander({super.key, required this.title, required this.children});
  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return Theme(
      data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
      child: ExpansionTile(
        tilePadding: const EdgeInsets.symmetric(horizontal: 14),
        childrenPadding: EdgeInsets.zero,
        title: Text(title, style: context.text.bodyLarge?.copyWith(color: context.colors.primary)),
        iconColor: context.colors.primary,
        collapsedIconColor: context.colors.primary,
        children: children,
      ),
    );
  }
}

// ---------------------------------------------------------------- forms

/// Label above the input.
class LabeledField extends StatelessWidget {
  const LabeledField({super.key, required this.label, required this.child});
  final String label;
  final Widget child;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 14),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: context.text.labelMedium?.copyWith(fontSize: 14, color: context.colors.inkSoft)),
        const SizedBox(height: 6),
        child,
      ],
    ),
  );
}

/// A pushed page: back arrow, small centred title, grey background.
class SubPage extends StatelessWidget {
  const SubPage({super.key, required this.title, required this.children, this.actions, this.floatingActionButton});
  final String title;
  final List<Widget> children;
  final List<Widget>? actions;
  final Widget? floatingActionButton;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(title), actions: actions),
    floatingActionButton: floatingActionButton,
    body: ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 96), children: children),
  );
}

// ---------------------------------------------------------------- loading and states

/// Loads [load] and rebuilds with its result; errors get a retry button. Reloads when [reloadKey] changes.
class Loader<T> extends StatefulWidget {
  const Loader({super.key, required this.load, required this.builder, this.reloadKey});

  final Future<T> Function() load;
  final Widget Function(BuildContext context, T data, Future<void> Function() reload) builder;
  final Object? reloadKey;

  @override
  State<Loader<T>> createState() => _LoaderState<T>();
}

class _LoaderState<T> extends State<Loader<T>> {
  late Future<T> _future = widget.load();

  @override
  void didUpdateWidget(covariant Loader<T> old) {
    super.didUpdateWidget(old);
    if (old.reloadKey != widget.reloadKey) _future = widget.load();
  }

  Future<void> _reload() async {
    final f = widget.load();
    setState(() => _future = f);
    try {
      await f;
    } catch (_) {
      // shown by the FutureBuilder
    }
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<T>(
      future: _future,
      builder: (context, snap) {
        if (snap.hasError) return ErrorPanel(message: errorText(snap.error!), onRetry: _reload);
        if (!snap.hasData) {
          return const Center(
            child: Padding(padding: EdgeInsets.all(32), child: CircularProgressIndicator()),
          );
        }
        return widget.builder(context, snap.data as T, _reload);
      },
    );
  }
}

class ErrorPanel extends StatelessWidget {
  const ErrorPanel({super.key, required this.message, this.onRetry});
  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.cloud_off_rounded, size: 40, color: context.colors.inkMuted),
            const SizedBox(height: 12),
            Text(message, textAlign: TextAlign.center, style: context.text.bodyLarge),
            if (onRetry != null) ...[
              const SizedBox(height: 16),
              OutlinedButton(onPressed: onRetry, child: const Text('Try again')),
            ],
          ],
        ),
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.icon, required this.title, required this.body, this.action});
  final IconData icon;
  final String title;
  final String body;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 8),
      child: Column(
        children: [
          IconBadge(icon, color: c.walking, size: 48, filled: false),
          const SizedBox(height: 12),
          Text(title, style: context.text.titleMedium, textAlign: TextAlign.center),
          const SizedBox(height: 4),
          Text(body, style: context.text.bodySmall, textAlign: TextAlign.center),
          if (action != null) ...[const SizedBox(height: 16), action!],
        ],
      ),
    );
  }
}

Future<bool> confirm(
  BuildContext context, {
  required String title,
  required String body,
  required String action,
  bool destructive = false,
}) async {
  final ok = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(title),
      content: Text(body),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
        FilledButton(
          style: destructive ? FilledButton.styleFrom(backgroundColor: context.colors.urgent) : null,
          onPressed: () => Navigator.pop(context, true),
          child: Text(action),
        ),
      ],
    ),
  );
  return ok ?? false;
}

void showMessage(BuildContext context, String text) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));

/// iOS-style segmented control: a grey rounded track with a white sliding pill.
class Segmented<T> extends StatelessWidget {
  const Segmented({super.key, required this.value, required this.options, required this.onChanged});
  final T value;
  final Map<T, String> options;
  final ValueChanged<T> onChanged;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final keys = options.keys.toList();
    final index = keys.indexOf(value);
    return Container(
      height: 40,
      padding: const EdgeInsets.all(3),
      decoration: BoxDecoration(color: const Color(0xFFE3E7EE), borderRadius: BorderRadius.circular(11)),
      child: LayoutBuilder(
        builder: (context, box) {
          final w = box.maxWidth / keys.length;
          return Stack(
            children: [
              AnimatedPositioned(
                duration: const Duration(milliseconds: 220),
                curve: Curves.easeOutCubic,
                left: w * index,
                top: 0,
                bottom: 0,
                width: w,
                child: Container(
                  decoration: BoxDecoration(
                    color: c.card,
                    borderRadius: BorderRadius.circular(8),
                    boxShadow: const [BoxShadow(color: Color(0x1F000000), blurRadius: 4, offset: Offset(0, 1))],
                  ),
                ),
              ),
              Row(
                children: [
                  for (final k in keys)
                    Expanded(
                      child: Semantics(
                        button: true,
                        selected: k == value,
                        child: InkWell(
                          borderRadius: BorderRadius.circular(8),
                          onTap: () => onChanged(k),
                          child: Center(
                            child: Text(
                              options[k]!,
                              style: TextStyle(
                                fontSize: 14,
                                fontWeight: k == value ? FontWeight.w700 : FontWeight.w500,
                                color: k == value ? c.ink : c.inkSoft,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            ],
          );
        },
      ),
    );
  }
}
