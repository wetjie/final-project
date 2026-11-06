import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../api/api_client.dart';
import '../api/models.dart';
import '../labels.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets.dart';
import 'rows.dart';

/// Phone notifications on/off, as a grouped-list row.
class NotificationSwitchRow extends StatelessWidget {
  const NotificationSwitchRow({super.key});

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Loader<bool>(
      load: api.notificationsEnabled,
      builder: (context, on, _) => _Toggle(initial: on),
    );
  }
}

class _Toggle extends StatefulWidget {
  const _Toggle({required this.initial});
  final bool initial;

  @override
  State<_Toggle> createState() => _ToggleState();
}

class _ToggleState extends State<_Toggle> {
  late bool _on = widget.initial;
  bool _busy = false;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return ListRow(
      icon: Icons.notifications_rounded,
      iconColor: c.flag,
      title: 'Phone notifications',
      subtitle: 'Push not set up yet; alerts stay in Notifications',
      chevron: false,
      trailing: Switch(
        value: _on,
        onChanged: _busy
            ? null
            : (v) async {
                setState(() => _busy = true);
                try {
                  final saved = await SessionScope.read(context).api.setNotificationsEnabled(v);
                  setState(() => _on = saved);
                } catch (e) {
                  if (context.mounted) showMessage(context, errorText(e));
                } finally {
                  if (mounted) setState(() => _busy = false);
                }
              },
      ),
    );
  }
}

Future<void> shareElderly(BuildContext context, Elderly person) async {
  final ctl = TextEditingController();
  final email = await showDialog<String>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text('Share ${person.fullName}'),
      content: TextField(
        controller: ctl,
        autofocus: true,
        keyboardType: TextInputType.emailAddress,
        decoration: const InputDecoration(hintText: 'Their GaitSafe AI account email'),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
        FilledButton(onPressed: () => Navigator.pop(context, ctl.text.trim()), child: const Text('Share')),
      ],
    ),
  );
  if (email == null || email.isEmpty || !context.mounted) return;
  try {
    await SessionScope.read(context).api.shareElderly(person.id, email);
    if (context.mounted) showMessage(context, 'Shared with $email.');
  } on ApiException catch (e) {
    if (context.mounted) {
      showMessage(context, e.status == 404 ? 'No GaitSafe AI account uses $email.' : e.describe());
    }
  }
}

class EditProfileScreen extends StatefulWidget {
  const EditProfileScreen({super.key});

  @override
  State<EditProfileScreen> createState() => _EditProfileScreenState();
}

class _EditProfileScreenState extends State<EditProfileScreen> {
  late final FamilyMember _me = SessionScope.read(context).member!;
  late final _name = TextEditingController(text: _me.fullName);
  late final _phone = TextEditingController(text: _me.phoneNumber ?? '');
  late final _relationship = TextEditingController(text: _me.relationship ?? '');
  bool _busy = false;

  Future<void> _save() async {
    if (_name.text.trim().isEmpty) return showMessage(context, 'Enter your name.');
    setState(() => _busy = true);
    final session = SessionScope.read(context);
    try {
      session.setMember(
        await session.api.updateMe(
          fullName: _name.text.trim(),
          phone: _phone.text.trim(),
          relationship: _relationship.text.trim(),
        ),
      );
      if (mounted) Navigator.pop(context);
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.describe());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: 'Your details',
      children: [
        Panel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              LabeledField(
                label: 'Name',
                child: TextField(controller: _name),
              ),
              LabeledField(
                label: 'Phone',
                child: TextField(controller: _phone, keyboardType: TextInputType.phone),
              ),
              LabeledField(
                label: 'Relationship',
                child: TextField(
                  controller: _relationship,
                  decoration: const InputDecoration(hintText: 'Son, daughter…'),
                ),
              ),
              const SizedBox(height: 20),
              FilledButton(onPressed: _busy ? null : _save, child: Text(_busy ? 'Saving…' : 'Save changes')),
            ],
          ),
        ),
      ],
    );
  }
}

class EditElderlyScreen extends StatefulWidget {
  const EditElderlyScreen({super.key, required this.elderly});
  final Elderly elderly;

  @override
  State<EditElderlyScreen> createState() => _EditElderlyScreenState();
}

class _EditElderlyScreenState extends State<EditElderlyScreen> {
  late final _name = TextEditingController(text: widget.elderly.fullName);
  late final _age = TextEditingController(text: widget.elderly.age?.toString() ?? '');
  late final _height = TextEditingController(text: widget.elderly.heightCm?.toString() ?? '');
  late String? _gender = widget.elderly.gender;
  bool _busy = false;

  Future<void> _save() async {
    final age = int.tryParse(_age.text.trim());
    final height = int.tryParse(_height.text.trim());
    if (_name.text.trim().isEmpty) return showMessage(context, 'Enter a name.');
    if (_age.text.trim().isNotEmpty && (age == null || age < 0 || age > 130)) {
      return showMessage(context, 'Age must be a whole number from 0 to 130.');
    }
    if (_height.text.trim().isNotEmpty && (height == null || height < 100 || height > 220)) {
      return showMessage(context, 'Height must be a whole number from 100 to 220 cm.');
    }
    setState(() => _busy = true);
    final session = SessionScope.read(context);
    try {
      await session.api.updateElderly(
        widget.elderly.id,
        fullName: _name.text.trim(),
        age: age,
        gender: _gender,
        heightCm: height,
        clearHeight: height == null,
      );
      await session.reloadElderly();
      session.changed();
      if (mounted) Navigator.pop(context);
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.describe());
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _delete() async {
    final ok = await confirm(
      context,
      title: 'Delete ${widget.elderly.fullName}?',
      body:
          'This removes the profile, every walk, result and alert, and all registered cameras, '
          'for every family member. This cannot be undone.',
      action: 'Delete everything',
      destructive: true,
    );
    if (!ok || !mounted) return;
    final session = SessionScope.read(context);
    try {
      await session.api.deleteElderly(widget.elderly.id);
      await session.reloadElderly();
      session.changed();
      if (mounted) Navigator.pop(context);
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: 'Monitored person',
      children: [
        Panel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              LabeledField(
                label: 'Name',
                child: TextField(controller: _name),
              ),
              LabeledField(
                label: 'Age',
                child: TextField(controller: _age, keyboardType: TextInputType.number),
              ),
              LabeledField(
                label: 'Gender',
                child: DropdownButtonFormField<String>(
                  initialValue: _gender,
                  hint: const Text('Choose'),
                  items: [for (final g in genderLabels.entries) DropdownMenuItem(value: g.key, child: Text(g.value))],
                  onChanged: (v) => setState(() => _gender = v),
                ),
              ),
              LabeledField(
                label: 'Height in cm',
                child: TextField(
                  controller: _height,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(
                    helperText: 'Used only to estimate distances. Leave empty to turn distance estimates off.',
                  ),
                ),
              ),
              const SizedBox(height: 20),
              FilledButton(onPressed: _busy ? null : _save, child: Text(_busy ? 'Saving…' : 'Save changes')),
            ],
          ),
        ),
        const SizedBox(height: 24),
        Grouped(
          children: [
            ListRow(
              title: 'Delete ${widget.elderly.fullName} and all data',
              destructive: true,
              chevron: false,
              onTap: _delete,
            ),
          ],
        ),
      ],
    );
  }
}

class CamerasScreen extends StatefulWidget {
  const CamerasScreen({super.key, required this.elderly});
  final Elderly elderly;

  @override
  State<CamerasScreen> createState() => _CamerasScreenState();
}

class _CamerasScreenState extends State<CamerasScreen> {
  int _rev = 0;

  Future<void> _register() async {
    final name = TextEditingController(text: 'Corridor camera');
    final fov = TextEditingController();
    var simulated = false;
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Register a camera'),
        content: StatefulBuilder(
          builder: (context, setDialogState) => Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              LabeledField(
                label: 'Name',
                child: TextField(controller: name),
              ),
              LabeledField(
                label: 'Vertical field of view, degrees (optional)',
                child: TextField(controller: fov, keyboardType: const TextInputType.numberWithOptions(decimal: true)),
              ),
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                value: simulated,
                onChanged: (v) => setDialogState(() => simulated = v ?? false),
                title: const Text('Simulated camera'),
                subtitle: const Text('For testing with the mock device. Only a server in demo mode accepts it.'),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Register')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    try {
      final d = await SessionScope.read(context).api.registerDevice(
        widget.elderly.id,
        name: name.text.trim(),
        vfovDeg: double.tryParse(fov.text.trim()),
        simulated: simulated,
      );
      if (!mounted) return;
      setState(() => _rev++);
      await _showKey(d);
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.describe());
    }
  }

  Future<void> _showKey(Device d) => showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (context) => AlertDialog(
      title: const Text('Camera key'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text("Enter this key in the camera's secrets.h. It is shown only now; the server keeps only a hash."),
          const SizedBox(height: 12),
          SelectableText(d.deviceKey ?? '', style: figures(context.text.bodyMedium)),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () async {
            await Clipboard.setData(ClipboardData(text: d.deviceKey ?? ''));
            if (context.mounted) showMessage(context, 'Key copied.');
          },
          child: const Text('Copy key'),
        ),
        FilledButton(onPressed: () => Navigator.pop(context), child: const Text('Done')),
      ],
    ),
  );

  Future<void> _moved(Device d) async {
    if (!await confirm(
      context,
      title: 'Did you move ${d.name}?',
      body: 'Walks are compared with the person\'s own earlier walks. A camera in a new place sees walking '
          'differently, so the sway check starts learning again: it needs at least 5 days and 40 walks from the '
          'new place before it can judge. Walks already recorded are kept.',
      action: 'Camera was moved',
    )) {
      return;
    }
    if (!mounted) return;
    try {
      await SessionScope.read(context).api.deviceMoved(widget.elderly.id, d.id);
      setState(() => _rev++);
      if (mounted) showMessage(context, 'Noted. The sway check starts learning again for this camera.');
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.message);
    }
  }

  Future<void> _remove(Device d) async {
    if (!await confirm(
      context,
      title: 'Remove ${d.name}?',
      body: 'The camera can no longer send walks. Walks it already sent are kept.',
      action: 'Remove camera',
      destructive: true,
    )) {
      return;
    }
    if (!mounted) return;
    try {
      await SessionScope.read(context).api.deleteDevice(widget.elderly.id, d.id);
      setState(() => _rev++);
    } on ApiException catch (e) {
      if (mounted) showMessage(context, e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    final c = context.colors;
    return SubPage(
      title: 'Cameras',
      children: [
        Loader<List<Device>>(
          reloadKey: _rev,
          load: () => api.devices(widget.elderly.id),
          builder: (context, devices, reload) => Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (final d in devices) ...[
                Grouped(
                  children: [
                    DeviceRow(device: d),
                    if (d.firmwareVersion != null || d.lastHeartbeat != null)
                      ListRow(title: 'Last report', subtitle: _heartbeat(d), chevron: false),
                    ListRow(
                      title: 'I moved this camera',
                      subtitle: d.placedAt == null
                          ? 'Tell the app after moving it, so its checks start learning again'
                          : 'Last moved ${formatDay(d.placedAt!.toLocal())}, ${formatTime(d.placedAt!.toLocal())}',
                      chevron: false,
                      onTap: () => _moved(d),
                    ),
                    ListRow(title: 'Remove camera', destructive: true, chevron: false, onTap: () => _remove(d)),
                  ],
                ),
                const SizedBox(height: 16),
              ],
              Grouped(
                children: [
                  ListRow(
                    icon: Icons.add_rounded,
                    iconColor: c.device,
                    title: 'Register a camera',
                    titleColor: c.primary,
                    chevron: false,
                    onTap: _register,
                  ),
                ],
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(4, 10, 4, 0),
                child: Text(
                  "Status comes only from the camera's own contact with the server. A camera counts as offline "
                  'after 3 minutes without contact (server default).',
                  style: context.text.bodySmall,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  String _heartbeat(Device d) {
    final h = d.lastHeartbeat ?? const {};
    return [
      if (d.firmwareVersion != null) 'Firmware ${d.firmwareVersion}',
      if (h['rssi_dbm'] != null) 'Wi-Fi ${h['rssi_dbm']} dBm',
      if (h['last_burst_fps'] != null) 'last walk ${(h['last_burst_fps'] as num).toStringAsFixed(1)} frames/s',
      if (h['uptime_s'] != null) 'up ${((h['uptime_s'] as num) / 3600).toStringAsFixed(1)} h',
    ].join(', ');
  }
}
