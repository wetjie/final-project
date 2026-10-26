import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets.dart';
import 'walk_detail_screen.dart';

/// Upload a walk video for analysis (origin `local_video`, or `simulated` for test or animated clips).
class UploadScreen extends StatefulWidget {
  const UploadScreen({super.key});

  @override
  State<UploadScreen> createState() => _UploadScreenState();
}

class _UploadScreenState extends State<UploadScreen> {
  static const _types = ['mp4', 'mov', 'avi', 'mkv', 'webm']; // backend ALLOWED_VIDEO_SUFFIXES
  PlatformFile? _file;
  List<int>? _bytes;
  bool _simulated = false;
  final _fov = TextEditingController();
  bool _busy = false;
  String? _error;

  Future<void> _pick() async {
    final f = await FilePicker.pickFile(type: FileType.custom, allowedExtensions: _types);
    if (f == null) return;
    final bytes = await f.readAsBytes();
    setState(() {
      _file = f;
      _bytes = bytes;
    });
  }

  Future<void> _upload() async {
    final f = _file, bytes = _bytes;
    if (f == null || bytes == null) return;
    final fov = double.tryParse(_fov.text.trim());
    if (_fov.text.trim().isNotEmpty && (fov == null || fov < 10 || fov > 170)) {
      setState(() => _error = 'Field of view must be a number from 10 to 170 degrees.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    final session = SessionScope.read(context);
    try {
      final rec = await session.api.uploadRecording(
        session.selected!.id,
        bytes: bytes,
        filename: f.name,
        simulated: _simulated,
        vfovDeg: fov,
      );
      session.changed();
      if (!mounted) return;
      Navigator.of(context).pop(true);
      // follow the analysis on the walk screen
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => WalkDetailScreen(recordingId: rec.id)));
    } on ApiException catch (e) {
      if (mounted) {
        setState(() => _error = e.status == 413 ? 'The video is larger than the server accepts.' : e.describe());
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final f = _file;
    final c = context.colors;
    return SubPage(
      title: 'Upload a walk video',
      children: [
        Panel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'Film one person walking across the frame (side view) or along a corridor towards the camera '
                '(front view), with the whole body and both feet visible.',
                style: context.text.bodyMedium,
              ),
              const SizedBox(height: 16),
              OutlinedButton.icon(
                onPressed: _busy ? null : _pick,
                icon: const Icon(Icons.video_file_outlined),
                label: Text(f == null ? 'Choose video' : 'Choose a different video'),
              ),
              if (f != null) ...[
                const SizedBox(height: 8),
                Text(
                  '${f.name}, ${(_bytes!.length / (1024 * 1024)).toStringAsFixed(1)} MB',
                  style: context.text.bodyMedium,
                ),
              ],
              const SizedBox(height: 8),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                value: _simulated,
                onChanged: _busy ? null : (v) => setState(() => _simulated = v),
                title: Text('Mark as simulated', style: context.text.titleSmall),
                subtitle: Text(
                  'For test clips, animations or actors. Simulated walks are labelled everywhere '
                  'and never compared with real ones.',
                  style: context.text.bodySmall,
                ),
              ),
              LabeledField(
                label: 'Camera vertical field of view, degrees (optional)',
                child: TextField(
                  controller: _fov,
                  enabled: !_busy,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: const InputDecoration(
                    hintText: '60',
                    helperText: 'Needed with the height for front-view distance estimates.',
                  ),
                ),
              ),
              if (_error != null) ...[
                const SizedBox(height: 16),
                Note(_error!, icon: Icons.error_outline, tone: c.urgent),
              ],
              const SizedBox(height: 24),
              FilledButton(
                onPressed: _busy || f == null ? null : _upload,
                child: Text(_busy ? 'Uploading…' : 'Upload and analyse'),
              ),
              const SizedBox(height: 10),
              Text(
                'By default the server deletes the video as soon as it has been analysed.',
                textAlign: TextAlign.center,
                style: context.text.bodySmall,
              ),
            ],
          ),
        ),
      ],
    );
  }
}
