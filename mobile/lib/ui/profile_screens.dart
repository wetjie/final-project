import 'dart:async';

import 'auth_screens.dart' show LoginScreen, phoneProblem, relations, serverCall;
import 'live.dart';
import 'package:flutter/material.dart';
import '../src/api/api_client.dart' show ApiException;

import 'alert_screens.dart';
import 'camera_binding.dart';
import 'camera_picture.dart';
import 'sample_data.dart';
import 'tokens.dart';
import 'widgets.dart';

/// One camera in Profile: its own on/off state and real last contact in the connected app (docs/app-issues.md U13).
Widget _cameraRow(BuildContext context, Camera c, bool on) {
  final contact = demo.live
      ? 'Last contact ${contactAgo(c.lastSeenAt, DateTime.now())}'
      : (on ? 'Last contact 2 min ago' : 'Last contact 10:50');
  return RowTile(
    leading: IconBox(Icons.videocam_outlined, bg: on ? C.greenTint : C.greyTint, color: on ? C.greenInk : C.greyInk),
    title: c.name,
    subtitle: contact,
    onTap: () => go(context, CameraScreen(c)),
    trailing: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 8,
          height: 8,
          decoration: BoxDecoration(color: on ? C.green : C.grey, shape: BoxShape.circle),
        ),
        const SizedBox(width: 6),
        Text(demo.live ? activityLabel(c.activity) ?? (on ? 'Online' : 'Offline') : (on ? 'Online' : 'Offline'),
            style: body(13, weight: FontWeight.w600, color: on ? C.greenInk : C.greySoft)),
      ],
    ),
  );
}

class _Avatar extends StatelessWidget {
  const _Avatar(this.text, {this.size = 56, this.teal = false});
  final String text;
  final double size;
  final bool teal;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        gradient: teal ? null : softGradient,
        color: teal ? C.tealTint : null,
        shape: BoxShape.circle,
      ),
      child: Text(text, style: head(size * 0.36, color: teal ? C.teal : C.violet)),
    );
  }
}

String _initials(String name) {
  final parts = name.trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty).toList();
  if (parts.isEmpty) return '?';
  return parts.take(2).map((p) => p[0].toUpperCase()).join();
}

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(listenable: demo, builder: (context, _) => _page(context));
  }

  Widget _page(BuildContext context) {
    final on = demo.cameraOn;
    return AppPage(
      gap: 16,
      children: [
        Text('Profile', style: head(26, color: C.violet)),
        Tap(
          onTap: () => go(context, const EditProfileScreen()), // the whole card, not only Edit (U35)
          child: CardBox(
          child: Row(
            children: [
              _Avatar(_initials(demo.userName)),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(demo.userName, style: head(18)),
                    Text(demo.email, style: body(13, color: C.muted)),
                    Text(demo.phone, style: body(13, color: C.muted)),
                  ],
                ),
              ),
              Tap(
                onTap: () => go(context, const EditProfileScreen()),
                child: Container(
                  height: 30,
                  alignment: Alignment.center,
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  decoration: BoxDecoration(
                    color: C.lilac,
                    border: Border.all(color: C.fieldLine),
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text('Edit', style: body(12, weight: FontWeight.w600, color: C.violetLink)),
                ),
              ),
            ],
          ),
        ),
        ),
        Section(
          'Who you look after',
          child: CardBox(
            padding: EdgeInsets.zero,
            child: RowTile(
              leading: const IconBox(Icons.elderly_rounded, bg: C.tealTint, color: C.teal, size: 48, round: true),
              title: demo.elderName.isEmpty ? 'Add the person you look after' : demo.elderName,
              subtitle: [
                if (demo.elderAge.isNotEmpty) '${demo.elderAge} years',
                if (demo.elderGender.isNotEmpty) demo.elderGender.toLowerCase(),
                if (demo.elderHeight.isNotEmpty) '${demo.elderHeight} cm',
              ].join(', '),
              onTap: () => go(context, const EditElderScreen()),
            ),
          ),
        ),
        if (live != null && demo.elderName.isNotEmpty) // the first person is added above (docs/app-issues.md U64)
          Section(
            live!.others.isEmpty ? 'More people' : 'Switch person',
            child: RowsCard(
              rows: [
                for (final e in live!.others)
                  RowTile(
                    leading: const IconBox(Icons.elderly_rounded, bg: C.lilac, color: C.violetLink),
                    title: e.fullName,
                    onTap: () => serverCall(context, () => live!.switchTo(e)),
                  ),
                RowTile(
                  leading: const IconBox(Icons.person_add_alt_rounded, bg: C.lilac, color: C.violetLink),
                  title: 'Add a person',
                  color: C.violetLink,
                  chevron: false,
                  onTap: () => go(context, const EditElderScreen(adding: true)),
                ),
              ],
            ),
          ),
        Section(
          'Camera',
          child: RowsCard(
            rows: [
              for (final c in demo.cameras)
                _cameraRow(context, c, demo.live ? c.online : on),
              RowTile(
                leading: const IconBox(Icons.add_rounded, bg: C.lilac, color: C.violetLink),
                title: 'Add a camera',
                color: C.violetLink,
                chevron: false,
                onTap: () => go(context, const AddCameraScreen()),
              ),
            ],
          ),
        ),
        Section(
          'Family who get alerts',
          child: RowsCard(
            rows: [
              RowTile(leading: _Avatar(_initials(demo.userName), size: 36), title: 'You'),
              for (final m in demo.family)
                RowTile(
                  leading: _Avatar(_initials(m.name), size: 36, teal: true),
                  title: m.name,
                  subtitle: m.email,
                  value: m.invited ? 'Invited' : null,
                ),
              RowTile(
                leading: const IconBox(Icons.person_add_alt_rounded, bg: C.lilac, color: C.violetLink, round: true),
                title: 'Add a family member',
                color: C.violetLink,
                chevron: false,
                onTap: () => go(context, const InviteScreen()),
              ),
            ],
          ),
        ),
        Section(
          'Settings',
          child: RowsCard(
            rows: [
              RowTile(
                leading: const IconBox(Icons.settings_outlined, bg: C.lilac, color: C.violetLink),
                title: 'Settings',
                subtitle: 'Alerts, language, privacy, account',
                onTap: () => go(context, const SettingsScreen()),
              ),
              RowTile(
                leading: const IconBox(Icons.info_outline_rounded, bg: C.skyTint, color: C.link),
                title: 'About these results',
                onTap: () => go(context, const AboutScreen()),
              ),
            ],
          ),
        ),
        Tap(
          onTap: () async {
            if (await confirm(context, 'Log out?', 'You will stop seeing alerts on this phone.', 'Log out')) {
              await live?.session.signOut();
              if (context.mounted) fadeTo(context, const LoginScreen());
            }
          },
          child: Container(
            height: 48,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: Colors.white,
              border: Border.all(color: const Color(0xFFF3C9C5)),
              borderRadius: BorderRadius.circular(16),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.logout_rounded, size: 18, color: C.redAction),
                const SizedBox(width: 8),
                Text('Log out', style: body(15, weight: FontWeight.w600, color: C.redAction)),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class EditProfileScreen extends StatefulWidget {
  const EditProfileScreen({super.key});

  @override
  State<EditProfileScreen> createState() => _EditProfileScreenState();
}

class _EditProfileScreenState extends State<EditProfileScreen> {
  late String _name = demo.userName;
  late String _email = demo.email;
  late String _phone = demo.phone;
  late String _relation = demo.relation;

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: 'Edit profile',
      children: [
        Field(
          label: 'Your name',
          icon: Icons.person_outline_rounded,
          hint: 'Full name',
          initial: _name,
          onChanged: (v) => _name = v,
        ),
        Field(
          label: 'Email',
          icon: Icons.mail_outline_rounded,
          hint: 'name@example.com',
          initial: _email,
          keyboard: TextInputType.emailAddress,
          onChanged: (v) => _email = v,
        ),
        Field(
          label: 'Phone (optional)',
          icon: Icons.phone_outlined,
          hint: '+60 12-345 6789',
          initial: _phone,
          keyboard: TextInputType.phone,
          onChanged: (v) => _phone = v,
        ),
        DropField(
          label: 'You are his or her',
          icon: Icons.favorite_border_rounded,
          hint: 'Choose one',
          options: relations,
          initial: _relation,
          onChanged: (v) => _relation = v,
        ),
        SoftButton(
          'Save',
          onTap: () async {
            if (phoneProblem(_phone) case final p?) return toast(context, p); // U65
            // shown only once the server saved it; a refused value goes back (docs/app-issues.md U39)
            final before = (demo.userName, demo.email, demo.phone, demo.relation);
            demo
              ..userName = _name.trim().isEmpty ? demo.userName : _name.trim()
              ..email = _email.trim()
              ..phone = _phone.trim()
              ..relation = _relation;
            final l = live;
            if (l != null && !await serverCall(context, l.saveMember)) {
              demo.update(() => demo
                ..userName = before.$1
                ..email = before.$2
                ..phone = before.$3
                ..relation = before.$4);
              return;
            }
            demo.update(() {});
            if (!context.mounted) return;
            toast(context, 'Saved');
            Navigator.pop(context);
          },
        ),
      ],
    );
  }
}

class EditElderScreen extends StatefulWidget {
  /// [adding]: a new person to look after, with empty fields (docs/app-issues.md U47).
  const EditElderScreen({super.key, this.adding = false});
  final bool adding;

  @override
  State<EditElderScreen> createState() => _EditElderScreenState();
}

class _EditElderScreenState extends State<EditElderScreen> {
  late String _name = widget.adding ? '' : demo.elderName;
  late String _age = widget.adding ? '' : demo.elderAge;
  late String _gender = widget.adding ? '' : demo.elderGender;
  late String _height = widget.adding ? '' : demo.elderHeight;

  Future<void> _add() async {
    final name = _name.trim();
    if (name.isEmpty) return toast(context, 'Enter a name.');
    final l = live;
    if (l == null) return;
    final ok = await serverCall(context, () => l.addPerson(
          name: name,
          age: int.tryParse(_age.trim()),
          gender: _gender.isEmpty ? null : _gender.toLowerCase(),
          heightCm: int.tryParse(_height.trim()),
        ));
    if (!ok || !mounted) return;
    toast(context, 'Added $name');
    Navigator.pop(context);
  }

  Future<void> _remove() async {
    final name = demo.elderName.isEmpty ? 'this person' : demo.elderName;
    if (!await confirm(
      context,
      'Remove $name?',
      'If other family members also look after $name, only you are removed and they keep everything. '
          'If you are the only one, $name and all walks, alerts and cameras are deleted. This cannot be undone.',
      'Remove',
    )) {
      return;
    }
    final l = live;
    if (l == null || !mounted) return;
    if (!await serverCall(context, l.removePerson) || !mounted) return;
    toast(context, 'Removed $name');
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: widget.adding ? 'Add a person' : 'Who you look after',
      children: [
        Field(
          label: 'Name',
          icon: Icons.person_outline_rounded,
          hint: 'e.g. Papa',
          initial: _name,
          onChanged: (v) => _name = v,
        ),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Field(
                label: 'Age',
                icon: Icons.cake_outlined,
                hint: 'e.g. 72',
                initial: _age,
                keyboard: TextInputType.number,
                onChanged: (v) => _age = v,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: DropField(
                label: 'Gender',
                icon: Icons.wc_rounded,
                hint: 'Choose',
                options: const ['Male', 'Female'],
                initial: _gender,
                onChanged: (v) => _gender = v,
              ),
            ),
          ],
        ),
        Field(
          label: 'Height (cm)',
          icon: Icons.height_rounded,
          hint: 'e.g. 165',
          initial: _height,
          keyboard: TextInputType.number,
          onChanged: (v) => _height = v,
        ),
        Text('Height lets the app estimate walking speed and stride length.', style: body(12, color: C.violetSoft)),
        if (widget.adding) SoftButton('Add', onTap: _add) else SoftButton(
          'Save',
          onTap: () async {
            // shown only once the server saved it; a refused value goes back (docs/app-issues.md U39)
            final before = (demo.elderName, demo.elderAge, demo.elderGender, demo.elderHeight);
            demo
              ..elderName = _name.trim().isEmpty ? demo.elderName : _name.trim()
              ..elderAge = _age.trim()
              ..elderGender = _gender
              ..elderHeight = _height.trim();
            final l = live;
            if (l != null && !await serverCall(context, l.saveElder)) {
              demo.update(() => demo
                ..elderName = before.$1
                ..elderAge = before.$2
                ..elderGender = before.$3
                ..elderHeight = before.$4);
              return;
            }
            demo.update(() {});
            if (!context.mounted) return;
            toast(context, 'Saved');
            Navigator.pop(context);
          },
        ),
        if (!widget.adding && live?.session.selected != null)
          RowsCard(
            rows: [
              RowTile(
                leading: const IconBox(Icons.person_remove_outlined, bg: C.redTint, color: C.redAction),
                title: 'Remove from my family',
                color: C.redAction,
                chevron: false,
                onTap: _remove,
              ),
            ],
          ),
      ],
    );
  }
}

class CameraScreen extends StatefulWidget {
  const CameraScreen(this.camera, {super.key});
  final Camera camera;

  @override
  State<CameraScreen> createState() => _CameraScreenState();
}

class _CameraScreenState extends State<CameraScreen> {
  late Camera camera = widget.camera;
  late String _angle = camera.vfov?.toString() ?? '';
  Timer? _wait;

  Timer? _now; // the "Now" row follows the camera while this page is open

  @override
  void initState() {
    super.initState();
    if (demo.live && camera.id != null) {
      _now = Timer.periodic(const Duration(seconds: 5), (_) async {
        final c = await live?.refreshCamera(camera).catchError((_) => null);
        if (mounted && c != null) setState(() => camera = c);
      });
    }
  }

  @override
  void dispose() {
    _wait?.cancel();
    _now?.cancel();
    super.dispose();
  }

  /// What the camera itself last said about detection (never assumed from the switch).
  String get _detectionNote => switch (camera.detectionOn) {
    null => 'The camera has not reported yet',
    final on when on == camera.detectionWanted => on ? 'Camera: watching for walks' : 'Camera: not watching',
    _ => camera.place == 'Online' ? 'Waiting for the camera…' : 'The camera will follow when it is back online',
  };

  Future<void> _setDetection(bool on) async {
    Camera? now;
    if (!await serverCall(context, () async => now = await live!.setDetection(camera, on))) return;
    if (!mounted || now == null) return;
    setState(() => camera = now!);
    // the camera checks every 5 s: look again a few times until it reports the new state
    var tries = 0;
    _wait?.cancel();
    _wait = Timer.periodic(const Duration(seconds: 3), (t) async {
      if (++tries > 6 || camera.detectionOn == camera.detectionWanted) return t.cancel();
      final c = await live?.refreshCamera(camera).catchError((_) => null);
      if (mounted && c != null) setState(() => camera = c);
    });
  }

  Future<void> _bindAgain() async {
    if (!await confirm(context, 'Bind again?',
        'The camera gets a new key and stops sending walks until it is bound over Bluetooth.', 'Continue')) {
      return;
    }
    if (!mounted) return;
    String? key;
    if (!await serverCall(context, () async => key = await live!.newCameraKey(camera)) || !mounted || key == null) {
      return;
    }
    go(context, BindCameraScreen(cameraName: camera.name, deviceKey: key!, api: live!.cameraApi,
        finder: BleCameraFinder(), onBound: live!.load));
  }

  @override
  Widget build(BuildContext context) {
    final on = demo.live ? camera.place == 'Online' : demo.cameraOn;
    return SubPage(
      title: camera.name,
      children: [
        RowsCard(
          rows: [
            RowTile(
              leading: const IconBox(Icons.wifi_rounded, bg: C.greenTint, color: C.greenInk),
              title: 'Status',
              value: on ? 'Online' : 'Offline',
            ),
            RowTile(
              leading: const IconBox(Icons.schedule_rounded, bg: C.skyTint, color: C.link),
              title: 'Last contact',
              value: demo.live ? (camera.lastSeen ?? 'Never') : (on ? '2 min ago' : '10:50'),
            ),
            // the connected app: no "State" row, it repeated Status (docs/app-issues.md U52)
            if (!demo.live)
              RowTile(
                leading: const IconBox(Icons.place_outlined, bg: C.tealTint, color: C.teal),
                title: 'Place',
                value: camera.place,
              ),
            if (demo.live && activityLabel(camera.activity) != null)
              RowTile(
                leading: const IconBox(Icons.sensors_rounded, bg: C.lilac, color: C.violetLink),
                title: 'Now',
                // an estimate only when the server says so: older firmware without live frames (U53)
                subtitle: camera.activityEstimated ? 'Estimated from when it last called' : null,
                value: activityLabel(camera.activity),
              ),
          ],
        ),
        if (demo.live && camera.id != null)
          RowsCard(
            rows: [
              RowTile(
                leading: const IconBox(Icons.directions_walk_rounded, bg: C.tealTint, color: C.teal),
                title: 'Watch for walks',
                subtitle: _detectionNote,
                onTap: () => _setDetection(!camera.detectionWanted), // the whole row, not only the switch (U35)
                trailing: Toggle(label: 'Watch for walks', value: camera.detectionWanted, onChanged: _setDetection),
              ),
              RowTile(
                leading: const IconBox(Icons.bluetooth_rounded, bg: C.lilac, color: C.violetLink),
                title: 'Bind again',
                subtitle: 'Move it to a new Wi-Fi',
                onTap: _bindAgain,
              ),
              RowTile(
                leading: const IconBox(Icons.videocam_outlined, bg: C.skyTint, color: C.link),
                title: 'Live picture',
                subtitle: 'To aim the camera',
                onTap: () => go(context, LivePictureScreen(title: camera.name, picture: live!.picture(camera), cameraOnline: camera.online)),
              ),
            ],
          ),
        if (demo.live) ...[
          Field(
            label: 'Camera view angle (degrees)',
            icon: Icons.photo_camera_outlined,
            hint: 'Top to bottom of the picture',
            initial: _angle,
            keyboard: TextInputType.number,
            onChanged: (v) => _angle = v,
          ),
          Text(
            'With the height, this lets new walks estimate speed and stride length. Measure it: stand D metres away, '
            'note the height H that fills the picture; the angle is 2 × atan(H ÷ 2D).',
            style: body(12, color: C.violetSoft),
          ),
          SoftButton(
            'Save angle',
            onTap: () async {
              final a = double.tryParse(_angle.trim());
              if (a == null) return toast(context, 'Enter the angle in degrees.');
              if (await serverCall(context, () => live!.setViewAngle(camera, a)) && context.mounted) {
                toast(context, 'Saved. New walks will use it.');
              }
            },
          ),
        ],
        RowsCard(
          rows: [
            RowTile(
              leading: const IconBox(Icons.help_outline_rounded, bg: C.lilac, color: C.violetLink),
              title: 'Camera not working?',
              onTap: () => go(context, const CameraHelpScreen()),
            ),
            RowTile(
              leading: const IconBox(Icons.delete_outline_rounded, bg: C.redTint, color: C.redAction),
              title: 'Remove camera',
              color: C.redAction,
              onTap: () async {
                if (await confirm(context, 'Remove camera?', 'New walks will not be seen.', 'Remove')) {
                  if (!context.mounted) return;
                  final l = live;
                  if (l != null) {
                    if (!await serverCall(context, () => l.removeCamera(camera))) return;
                  } else {
                    demo.update(() => demo.cameras = [...demo.cameras]..remove(camera));
                  }
                  if (context.mounted) Navigator.pop(context);
                }
              },
            ),
          ],
        ),
      ],
    );
  }
}

class AddCameraScreen extends StatefulWidget {
  const AddCameraScreen({super.key});

  @override
  State<AddCameraScreen> createState() => _AddCameraScreenState();
}

class _AddCameraScreenState extends State<AddCameraScreen> {
  String _name = '';
  String _place = '';

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: 'Add a camera',
      children: [
        CardBox(
          child: Text(
            'Plug the camera in near where he usually walks, then give it a name.',
            style: body(14, color: C.inkSoft),
          ),
        ),
        Field(
          label: 'Camera name',
          icon: Icons.videocam_outlined,
          hint: 'e.g. Living room camera',
          onChanged: (v) => _name = v,
        ),
        Field(label: 'Place', icon: Icons.place_outlined, hint: 'e.g. Living room', onChanged: (v) => _place = v),
        SoftButton(
          'Add camera',
          onTap: () async {
            if (_name.trim().isEmpty) return toast(context, 'Give the camera a name first.');
            final l = live;
            if (l != null) {
              String? key;
              final name = _name.trim();
              if (!await serverCall(context, () async => key = await l.addCamera(name))) return;
              if (!context.mounted || key == null) return;
              // bind it over Bluetooth now (docs/camera-control.md); the server shows the key only once
              await Navigator.of(context).pushReplacement(
                MaterialPageRoute<void>(
                  builder: (_) => BindCameraScreen(
                    cameraName: name,
                    deviceKey: key!,
                    api: l.cameraApi,
                    finder: BleCameraFinder(),
                    onBound: l.load,
                  ),
                ),
              );
              return;
            } else {
              demo.update(() => demo.cameras = [...demo.cameras, Camera(_name.trim(), _place.trim())]);
            }
            if (context.mounted) Navigator.pop(context);
          },
        ),
      ],
    );
  }
}

class InviteScreen extends StatefulWidget {
  const InviteScreen({super.key});

  @override
  State<InviteScreen> createState() => _InviteScreenState();
}

class _InviteScreenState extends State<InviteScreen> {
  String _email = '';
  String? _problem; // stays on the page, unlike a toast (docs/app-issues.md U40)

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: 'Add a family member',
      children: [
        Text(
          'They need the GaitSafe AI app and their own account first. Enter the email they signed up with; '
          'they will then see the walks and get the alerts too.',
          style: body(13, color: C.violetSoft),
        ),
        Field(
          label: 'Email',
          icon: Icons.mail_outline_rounded,
          hint: 'name@example.com',
          keyboard: TextInputType.emailAddress,
          onChanged: (v) => _email = v,
        ),
        if (_problem != null) Text(_problem!, style: body(13, weight: FontWeight.w600, color: C.redAction)),
        SoftButton(
          'Add to family',
          onTap: () async {
            final email = _email.trim();
            if (!email.contains('@')) return setState(() => _problem = 'Enter an email address.');
            final l = live;
            if (l != null) {
              try {
                await l.share(email);
              } on ApiException catch (e) {
                if (mounted) setState(() => _problem = addMemberProblem(e, email));
                return;
              }
            } else {
              demo.update(() => demo.family = [...demo.family, FamilyMember(email.split('@').first, email, invited: true)]);
            }
            if (!context.mounted) return;
            toast(context, 'Added to your family');
            Navigator.pop(context);
          },
        ),
        if (!demo.live) Text('No one is added in this sample.', style: body(12, color: C.muted)),
      ],
    );
  }
}

/// The sentence for a refused Add a family member (U40).
String addMemberProblem(ApiException e, String email) => switch (e.status) {
      404 => '$email has no GaitSafe AI account yet. Ask them to install the app and sign up, then add them here.',
      409 => 'They are already in your family.',
      _ => e.describe(),
    };

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  static final sizes = {1.0: 'Standard', 1.15: 'Large', 1.3: 'Largest'};

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: demo,
      builder: (context, _) {
        Widget sw(String key, IconData icon, Color bg, Color fg, String title, [String? sub]) => RowTile(
          leading: IconBox(icon, bg: bg, color: fg),
          title: title,
          subtitle: sub,
          trailing: Toggle(label: title, value: demo.toggles[key]!, onChanged: (v) => demo.toggle(key, v)),
        );
        Widget row(IconData icon, Color bg, Color fg, String title, VoidCallback onTap, {String? value, Color color = C.ink}) =>
            RowTile(leading: IconBox(icon, bg: bg, color: fg), title: title, value: value, color: color, onTap: onTap);
        return SubPage(
          title: 'Settings',
          children: [
            Section(
              'Alerts',
              child: RowsCard(
                rows: [
                  sw('push', Icons.notifications_none_rounded, C.lilac, C.violetLink, 'Alerts on this phone'),
                  sw('red', Icons.person_rounded, C.redTint, C.redInk, say('Check on him'), 'Big sway on a walk'),
                  sw('yellow', Icons.priority_high_rounded, C.yellowTint, C.yellowInk, 'Walking changed', 'Daily check'),
                  sw('grey', Icons.videocam_off_outlined, C.greyTint, C.greyInk, 'Camera off', demo.cameraOffAfterText),
                ],
              ),
            ),
            Section(
              'Display',
              child: RowsCard(
                rows: [
                  row(Icons.language_rounded, C.skyTint, C.link, 'Language', () => _language(context), value: 'English'),
                  row(
                    Icons.text_fields_rounded,
                    C.skyTint,
                    C.link,
                    'Text size',
                    () => _textSize(context),
                    value: sizes[demo.textScale],
                  ),
                ],
              ),
            ),
            Section(
              'Privacy',
              child: RowsCard(
                rows: [
                  // recordings follow the server's retention, the same for every walk (docs/app-issues.md U41)
                  RowTile(
                    leading: const IconBox(Icons.videocam_outlined, bg: C.greenTint, color: C.greenInk),
                    title: 'Walk recordings',
                    subtitle: demo.retentionText,
                  ),
                  row(Icons.shield_outlined, C.greenTint, C.greenInk, 'How your data is used', () {
                    go(context, const _PrivacyScreen());
                  }),
                ],
              ),
            ),
            Section(
              'Account',
              child: RowsCard(
                rows: [
                  row(Icons.lock_outline_rounded, C.lilac, C.violetLink, 'Change password', () {
                    go(context, const ChangePasswordScreen());
                  }),
                  row(Icons.delete_outline_rounded, C.redTint, C.redAction, 'Delete account', () async {
                    if (await confirm(
                      context,
                      'Delete account?',
                      'Your account and walk history will be deleted. This cannot be undone.',
                      'Delete',
                    )) {
                      if (context.mounted) fadeTo(context, const LoginScreen());
                    }
                  }, color: C.redAction),
                ],
              ),
            ),
            Section(
              'About',
              child: RowsCard(
                rows: [
                  RowTile(
                    leading: const IconBox(Icons.info_outline_rounded, bg: C.skyTint, color: C.link),
                    title: 'About these results',
                    onTap: () => go(context, const AboutScreen()),
                  ),
                  const RowTile(
                    leading: IconBox(Icons.smartphone_rounded, bg: C.greyTint, color: C.greyInk),
                    title: 'App version',
                    value: '1.0',
                  ),
                ],
              ),
            ),
          ],
        );
      },
    );
  }

  void _sheet(BuildContext context, String title, List<Widget> rows) {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.all(12),
                child: Text(title, style: head(16, weight: FontWeight.w700)),
              ),
              ...rows,
            ],
          ),
        ),
      ),
    );
  }

  void _language(BuildContext context) {
    _sheet(context, 'Language', [
      ListTile(
        title: Text('English', style: body(15, weight: FontWeight.w600)),
        trailing: const Icon(Icons.check_rounded, color: C.violetLink),
        onTap: () => Navigator.pop(context),
      ),
      Padding(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
        child: Text('More languages are coming.', style: body(13, color: C.muted)),
      ),
    ]);
  }

  void _textSize(BuildContext context) {
    _sheet(context, 'Text size', [
      for (final e in sizes.entries)
        ListTile(
          title: Text(e.value, style: body(15, weight: FontWeight.w600)),
          trailing: e.key == demo.textScale ? const Icon(Icons.check_rounded, color: C.violetLink) : null,
          onTap: () {
            demo.update(() => demo.textScale = e.key);
            live?.keepTextScale(); // kept for the next opening (U42)
            Navigator.pop(context);
          },
        ),
    ]);
  }
}

class ChangePasswordScreen extends StatefulWidget {
  const ChangePasswordScreen({super.key});

  @override
  State<ChangePasswordScreen> createState() => _ChangePasswordScreenState();
}

class _ChangePasswordScreenState extends State<ChangePasswordScreen> {
  String _old = '';
  String _new = '';
  String _again = '';

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: 'Change password',
      children: [
        Field(
          label: 'Current password',
          icon: Icons.lock_outline_rounded,
          hint: 'Your password',
          password: true,
          onChanged: (v) => _old = v,
        ),
        Field(
          label: 'New password',
          icon: Icons.lock_outline_rounded,
          hint: 'At least 8 characters',
          password: true,
          onChanged: (v) => _new = v,
        ),
        Field(
          label: 'New password again',
          icon: Icons.lock_outline_rounded,
          hint: 'Type it again',
          password: true,
          onChanged: (v) => _again = v,
        ),
        SoftButton(
          'Change password',
          onTap: () async {
            if (_old.isEmpty) return toast(context, 'Enter your current password.');
            if (_new.length < 8) return toast(context, 'Use at least 8 characters.');
            if (_new != _again) return toast(context, 'The two new passwords do not match.');
            final l = live;
            if (l == null) {
              toast(context, 'Nothing is saved in this sample.');
              return Navigator.pop(context);
            }
            // docs/app-issues.md U49: really changed on the server now
            if (!await serverCall(context, () => l.session.api.changePassword(_old, _new))) return;
            if (!context.mounted) return;
            toast(context, 'Password changed');
            Navigator.pop(context);
          },
        ),
      ],
    );
  }
}

class _PrivacyScreen extends StatelessWidget {
  const _PrivacyScreen();

  @override
  Widget build(BuildContext context) {
    return InfoScreen(
      title: 'How your data is used',
      lines: [
        'Each walk is recorded by the camera and analysed online by GaitSafe AI.',
        'Walk recordings: ${demo.retentionText.toLowerCase()}.',
        'Only family on this account can see the results.',
      ],
    );
  }
}

class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return InfoScreen(
      title: 'About these results',
      lines: [
        say('The app looks for changes in how he walks and tells you when it is worth checking on him.'),
        'It is not a diagnosis. It cannot detect, predict or rule out a stroke. Its fall alert is new and can miss falls: in tests it found about 9 of 10 staged falls and wrongly alerted on about 4 in 10 other movements.',
        'Numbers that start with "about" are estimates. Values from the front camera are a guide, not an exact measurement.',
      ],
    );
  }
}
