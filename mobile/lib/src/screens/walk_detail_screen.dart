import 'dart:async';

import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../labels.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets.dart';

/// One walk (UC3 / UC5): the outcome as a plain header, the key measurements as a grouped list
/// (all of them one tap away), then the server's reasons and disclaimer. Replaces the
/// prototype's video playback: videos are deleted after analysis (privacy).
class WalkDetailScreen extends StatefulWidget {
  const WalkDetailScreen({super.key, required this.recordingId});
  final String recordingId;

  @override
  State<WalkDetailScreen> createState() => _WalkDetailScreenState();
}

/// The measurements shown first, in this order, when the walk has them.
const _keyMetrics = ['cadence', 'stride_time', 'step_time', 'stance_time_symmetry_ratio'];

class _WalkDetailScreenState extends State<WalkDetailScreen> {
  Recording? _rec;
  Object? _error;
  Timer? _poll;
  bool _busy = false;
  bool _showAll = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final r = await SessionScope.read(context).api.recording(widget.recordingId);
      if (!mounted) return;
      final wasBusy = _rec?.summary.isBusy ?? false;
      setState(() {
        _rec = r;
        _error = null;
      });
      _poll?.cancel();
      if (r.summary.isBusy) {
        _poll = Timer(const Duration(seconds: 3), _load);
      } else if (wasBusy) {
        SessionScope.read(context).changed(); // analysis finished: other tabs reload
      }
    } catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  Future<void> _retry() async {
    setState(() => _busy = true);
    try {
      await SessionScope.read(context).api.retryRecording(widget.recordingId);
      await _load();
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _delete() async {
    final ok = await confirm(
      context,
      title: 'Delete this walk?',
      body: 'Its results are removed for every family member and from the trends. This cannot be undone.',
      action: 'Delete walk',
      destructive: true,
    );
    if (!ok || !mounted) return;
    final session = SessionScope.read(context);
    try {
      await session.api.deleteRecording(widget.recordingId);
      session.changed();
      if (mounted) Navigator.of(context).pop();
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final r = _rec;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Walk'),
        actions: [
          if (r != null && !r.summary.isBusy)
            IconButton(tooltip: 'Delete walk', onPressed: _delete, icon: const Icon(Icons.delete_outline_rounded)),
        ],
      ),
      body: r == null
          ? (_error != null
                ? ErrorPanel(message: errorText(_error!), onRetry: _load)
                : const Center(child: CircularProgressIndicator()))
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 24), children: _content(context, r)),
            ),
    );
  }

  List<Widget> _content(BuildContext context, Recording r) {
    final s = r.summary;
    final a = r.analysis;
    final c = context.colors;
    final (icon, color, words) = outcomeStyle(
      context,
      status: s.status,
      outcome: s.outcome,
      qualityPassed: s.qualityPassed,
    );
    final flagged = a?.assessment?.outcome == 'flagged';
    final passed = a != null && a.qualityPassed;
    return [
      // header: the outcome, plainly
      Padding(
        padding: const EdgeInsets.fromLTRB(4, 8, 4, 0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(formatWhen(s.capturedAt), style: context.text.labelMedium),
            const SizedBox(height: 6),
            Semantics(
              header: true,
              child: Row(
                children: [
                  ExcludeSemantics(child: Icon(icon, color: color, size: 28)),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(words, style: context.text.headlineSmall?.copyWith(color: flagged ? c.flag : c.ink)),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 6,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  [
                    if (s.view != null) viewLabels[s.view] ?? s.view!,
                    if (!s.isSimulated) originLabels[s.origin] ?? s.origin,
                    if (passed) '${a.cyclesDetected} gait cycles',
                  ].join(', '),
                  style: context.text.bodyMedium,
                ),
                if (s.isSimulated) const SimulatedTag(),
              ],
            ),
            if (passed && a.assessment != null) ...[
              const SizedBox(height: 12),
              Text(outcomeHelp[a.assessment!.outcome] ?? '', style: context.text.bodyLarge),
            ],
            if (s.isBusy) ...[
              const SizedBox(height: 16),
              const LinearProgressIndicator(),
              const SizedBox(height: 8),
              Text('${recordingStatusLabels[s.status]}. This page updates by itself.', style: context.text.bodyMedium),
            ],
          ],
        ),
      ),
      if (flagged) ...[const SizedBox(height: 16), const FastAdvice()],
      if (s.status == 'failed') ..._failed(context, r),
      if (a != null && !a.qualityPassed) ..._unusable(context, a),
      if (passed) ...[
        const SectionHeader('Measurements'),
        if (a.view == 'front') ...[
          Note(frontViewNote, icon: Icons.science_outlined, tone: c.flag),
          const SizedBox(height: 12),
        ],
        _measurements(context, a),
        if (a.assessment != null) ..._about(context, a.assessment!),
      ],
      const SizedBox(height: 16),
      const SafetyLine(),
    ];
  }

  Widget _measurements(BuildContext context, Analysis a) {
    int rank(Metric m) {
      final i = metricOrder.indexOf(m.name);
      return i < 0 ? metricOrder.length : i;
    }

    final all = [...a.metrics]..sort((x, y) => rank(x).compareTo(rank(y)));
    final shown = _showAll
        ? all
        : [
            for (final m in all)
              if (_keyMetrics.contains(m.name)) m,
          ];
    return Grouped(
      children: [
        for (final m in shown) MetricRow(metric: m, withNote: _showAll),
        ListRow(
          title: _showAll ? 'Show fewer' : 'Show all ${all.length} measurements and notes',
          titleColor: context.colors.primary,
          chevron: false,
          trailing: Icon(
            _showAll ? Icons.expand_less_rounded : Icons.expand_more_rounded,
            color: context.colors.primary,
          ),
          onTap: () => setState(() => _showAll = !_showAll),
        ),
      ],
    );
  }

  List<Widget> _about(BuildContext context, Assessment as) {
    final c = context.colors;
    return [
      const SectionHeader('About this result'),
      Panel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            for (final reason in as.reasons)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Padding(
                      padding: const EdgeInsets.only(top: 8, right: 10),
                      child: Container(
                        width: 5,
                        height: 5,
                        decoration: BoxDecoration(color: c.inkMuted, shape: BoxShape.circle),
                      ),
                    ),
                    Expanded(child: Text(reason, style: context.text.bodyLarge)),
                  ],
                ),
              ),
            Text(
              '${methodLabels[as.method] ?? as.method}${as.modelVersion == null ? '' : ', ${as.modelVersion}'}',
              style: context.text.bodySmall,
            ),
            const SizedBox(height: 12),
            Note(as.disclaimer),
          ],
        ),
      ),
    ];
  }

  List<Widget> _failed(BuildContext context, Recording r) => [
    const SectionHeader('What happened'),
    Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            recordingErrorLabels[r.errorCode] ?? r.errorMessage ?? 'The analysis did not finish.',
            style: context.text.bodyLarge,
          ),
          if (r.errorMessage != null && recordingErrorLabels.containsKey(r.errorCode)) ...[
            const SizedBox(height: 4),
            Text(r.errorMessage!, style: context.text.bodySmall),
          ],
          const SizedBox(height: 16),
          if (r.videoStored)
            FilledButton(onPressed: _busy ? null : _retry, child: const Text('Analyse again'))
          else
            Text('The video is no longer on the server. Upload it again to retry.', style: context.text.bodyMedium),
        ],
      ),
    ),
  ];

  List<Widget> _unusable(BuildContext context, Analysis a) => [
    const SectionHeader('Why the video could not be used'),
    Grouped(
      children: [
        for (final i in a.issues)
          ListRow(icon: Icons.videocam_off_rounded, iconColor: context.colors.quiet, title: i.message, chevron: false),
      ],
    ),
    Padding(
      padding: const EdgeInsets.fromLTRB(4, 10, 4, 0),
      child: Text('No measurements or assessment were made from this walk.', style: context.text.bodySmall),
    ),
  ];
}

/// One measurement as a grouped-list row: name and label on the left, value on the right,
/// the engine's note underneath when [withNote].
class MetricRow extends StatelessWidget {
  const MetricRow({super.key, required this.metric, this.withNote = true});
  final Metric metric;
  final bool withNote;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final m = metric;
    final available = m.status != 'unavailable' && m.value != null;
    return MergeSemantics(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(metricLabel(m.name), style: context.text.bodyLarge),
                      const SizedBox(height: 3),
                      MeasurementTag(m.status),
                    ],
                  ),
                ),
                Text(
                  available ? formatValue(m.value, m.unit) : '—',
                  style: figures(
                    TextStyle(fontSize: 17, fontWeight: FontWeight.w600, color: available ? c.ink : c.inkMuted),
                  ),
                ),
              ],
            ),
            if (withNote && m.note != null && m.note!.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(m.note!, style: context.text.bodySmall),
            ],
          ],
        ),
      ),
    );
  }
}
