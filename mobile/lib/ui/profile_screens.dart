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
import 'language.dart';

/// One camera in Profile: its own on/off state and real last contact in the connected app (docs/app-issues.md U13).
Widget _cameraRow(BuildContext context, Camera c, bool on) {
  final contact = demo.live
      ? tr.lastContactWhen(contactAgo(c.lastSeenAt, DateTime.now()))
      : (on ? tr.lastContactSample : tr.lastContactSample2);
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
        Text(demo.live ? activityLabel(c.activity) ?? (on ? tr.online : tr.offline) : (on ? tr.online : tr.offline),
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
        Text(tr.profile, style: head(26, color: C.violet)),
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
                  child: Text(tr.edit, style: body(12, weight: FontWeight.w600, color: C.violetLink)),
                ),
              ),
            ],
          ),
        ),
        ),
        Section(
          tr.whoYouLookAfter,
          child: CardBox(
            padding: EdgeInsets.zero,
            child: RowTile(
              leading: const IconBox(Icons.elderly_rounded, bg: C.tealTint, color: C.teal, size: 48, round: true),
              title: demo.elderName.isEmpty ? tr.addThePersonYouLookAfter : demo.elderName,
              subtitle: [
                if (demo.elderAge.isNotEmpty) tr.ageYears(demo.elderAge),
                if (demo.elderGender.isNotEmpty) language.value == 'zh' ? genderText(demo.elderGender) : demo.elderGender.toLowerCase(),
                if (demo.elderHeight.isNotEmpty) tr.heightCm(demo.elderHeight),
              ].join(tr.listSep),
              onTap: () => go(context, const EditElderScreen()),
            ),
          ),
        ),
        if (live != null && demo.elderName.isNotEmpty) // the first person is added above (docs/app-issues.md U64)
          Section(
            live!.others.isEmpty ? tr.morePeople : tr.switchPerson,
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
                  title: tr.addAPerson,
                  color: C.violetLink,
                  chevron: false,
                  onTap: () => go(context, const EditElderScreen(adding: true)),
                ),
              ],
            ),
          ),
        Section(
          tr.camera,
          child: RowsCard(
            rows: [
              for (final c in demo.cameras)
                _cameraRow(context, c, demo.live ? c.online : on),
              RowTile(
                leading: const IconBox(Icons.add_rounded, bg: C.lilac, color: C.violetLink),
                title: tr.addACamera,
                color: C.violetLink,
                chevron: false,
                onTap: () => go(context, const AddCameraScreen()),
              ),
            ],
          ),
        ),
        Section(
          tr.familyWhoGetAlerts,
          child: RowsCard(
            rows: [
              RowTile(leading: _Avatar(_initials(demo.userName), size: 36), title: tr.you),
              for (final m in demo.family)
                RowTile(
                  leading: _Avatar(_initials(m.name), size: 36, teal: true),
                  title: m.name,
                  subtitle: m.email,
                  value: m.invited ? tr.invited : null,
                ),
              RowTile(
                leading: const IconBox(Icons.person_add_alt_rounded, bg: C.lilac, color: C.violetLink, round: true),
                title: tr.addAFamilyMember,
                color: C.violetLink,
                chevron: false,
                onTap: () => go(context, const InviteScreen()),
              ),
            ],
          ),
        ),
        Section(
          tr.settings,
          child: RowsCard(
            rows: [
              RowTile(
                leading: const IconBox(Icons.settings_outlined, bg: C.lilac, color: C.violetLink),
                title: tr.settings,
                subtitle: tr.alertsLanguagePrivacyAccount,
                onTap: () => go(context, const SettingsScreen()),
              ),
              RowTile(
                leading: const IconBox(Icons.info_outline_rounded, bg: C.skyTint, color: C.link),
                title: tr.aboutTheseResults,
                onTap: () => go(context, const AboutScreen()),
              ),
            ],
          ),
        ),
        Tap(
          onTap: () async {
            if (await confirm(context, tr.logOut, tr.youWillStopSeeingAlertsOn, tr.logOut2)) {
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
                Text(tr.logOut2, style: body(15, weight: FontWeight.w600, color: C.redAction)),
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
      title: tr.editProfile,
      children: [
        Field(
          label: tr.yourName,
          icon: Icons.person_outline_rounded,
          hint: tr.fullName,
          initial: _name,
          onChanged: (v) => _name = v,
        ),
        Field(
          label: tr.email,
          icon: Icons.mail_outline_rounded,
          hint: tr.nameExampleCom,
          initial: _email,
          keyboard: TextInputType.emailAddress,
          onChanged: (v) => _email = v,
        ),
        Field(
          label: tr.phoneOptional,
          icon: Icons.phone_outlined,
          hint: '+60 12-345 6789',
          initial: _phone,
          keyboard: TextInputType.phone,
          onChanged: (v) => _phone = v,
        ),
        DropField(
          label: tr.youAreHisOrHer,
          icon: Icons.favorite_border_rounded,
          hint: tr.chooseOne,
          options: relations, show: relationText,
          initial: _relation,
          onChanged: (v) => _relation = v,
        ),
        SoftButton(
          tr.save,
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
            toast(context, tr.saved);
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
    if (name.isEmpty) return toast(context, tr.enterAName);
    final l = live;
    if (l == null) return;
    final ok = await serverCall(context, () => l.addPerson(
          name: name,
          age: int.tryParse(_age.trim()),
          gender: _gender.isEmpty ? null : _gender.toLowerCase(),
          heightCm: int.tryParse(_height.trim()),
        ));
    if (!ok || !mounted) return;
    toast(context, tr.addedName(name));
    Navigator.pop(context);
  }

  Future<void> _remove() async {
    final name = demo.elderName.isEmpty ? tr.thisPerson : demo.elderName;
    if (!await confirm(
      context,
      tr.removeNameQ(name),
      tr.removePersonBody(name),
      tr.remove,
    )) {
      return;
    }
    final l = live;
    if (l == null || !mounted) return;
    if (!await serverCall(context, l.removePerson) || !mounted) return;
    toast(context, tr.removedName(name));
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    return SubPage(
      title: widget.adding ? tr.addAPerson : tr.whoYouLookAfter,
      children: [
        Field(
          label: tr.name,
          icon: Icons.person_outline_rounded,
          hint: tr.eGPapa,
          initial: _name,
          onChanged: (v) => _name = v,
        ),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Field(
                label: tr.age,
                icon: Icons.cake_outlined,
                hint: tr.eG72,
                initial: _age,
                keyboard: TextInputType.number,
                onChanged: (v) => _age = v,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: DropField(
                label: tr.gender,
                icon: Icons.wc_rounded,
                hint: tr.choose,
                options: const ['Male', 'Female'],
                show: genderText,
                initial: _gender,
                onChanged: (v) => _gender = v,
              ),
            ),
          ],
        ),
        Field(
          label: tr.heightCm2,
          icon: Icons.height_rounded,
          hint: tr.eG165,
          initial: _height,
          keyboard: TextInputType.number,
          onChanged: (v) => _height = v,
        ),
        Text(tr.heightLetsTheAppEstimateWalking, style: body(12, color: C.violetSoft)),
        if (widget.adding) SoftButton(tr.add, onTap: _add) else SoftButton(
          tr.save,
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
            toast(context, tr.saved);
            Navigator.pop(context);
          },
        ),
        if (!widget.adding && live?.session.selected != null)
          RowsCard(
            rows: [
              RowTile(
                leading: const IconBox(Icons.person_remove_outlined, bg: C.redTint, color: C.redAction),
                title: tr.removeFromMyFamily,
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

  Timer? _now; // the tr.now row follows the camera while this page is open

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
    null => tr.theCameraHasNotReportedYet,
    final on when on == camera.detectionWanted => on ? tr.cameraWatchingForWalks : tr.cameraNotWatching,
    _ => camera.place == 'Online' ? tr.waitingForTheCamera : tr.theCameraWillFollowWhenIt,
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
    if (!await confirm(context, tr.bindAgain,
        tr.theCameraGetsANewKey, tr.continueText)) {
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
              title: tr.status,
              value: on ? tr.online : tr.offline,
            ),
            RowTile(
              leading: const IconBox(Icons.schedule_rounded, bg: C.skyTint, color: C.link),
              title: tr.lastContact,
              value: demo.live ? (camera.lastSeen ?? tr.never) : (on ? tr.t2MinAgo : '10:50'),
            ),
            // the connected app: no "State" row, it repeated Status (docs/app-issues.md U52)
            if (!demo.live)
              RowTile(
                leading: const IconBox(Icons.place_outlined, bg: C.tealTint, color: C.teal),
                title: tr.place,
                value: placeText(camera.place),
              ),
            if (demo.live && activityLabel(camera.activity) != null)
              RowTile(
                leading: const IconBox(Icons.sensors_rounded, bg: C.lilac, color: C.violetLink),
                title: tr.now,
                // an estimate only when the server says so: older firmware without live frames (U53)
                subtitle: camera.activityEstimated ? tr.estimatedFromWhenItLastCalled : null,
                value: activityLabel(camera.activity),
              ),
          ],
        ),
        if (demo.live && camera.id != null)
          RowsCard(
            rows: [
              RowTile(
                leading: const IconBox(Icons.directions_walk_rounded, bg: C.tealTint, color: C.teal),
                title: tr.watchForWalks,
                subtitle: _detectionNote,
                onTap: () => _setDetection(!camera.detectionWanted), // the whole row, not only the switch (U35)
                trailing: Toggle(label: tr.watchForWalks, value: camera.detectionWanted, onChanged: _setDetection),
              ),
              RowTile(
                leading: const IconBox(Icons.bluetooth_rounded, bg: C.lilac, color: C.violetLink),
                title: tr.bindAgain2,
                subtitle: tr.moveItToANewWi,
                onTap: _bindAgain,
              ),
              RowTile(
                leading: const IconBox(Icons.videocam_outlined, bg: C.skyTint, color: C.link),
                title: tr.livePicture,
                subtitle: tr.toAimTheCamera,
                onTap: () => go(context, LivePictureScreen(title: camera.name, picture: live!.picture(camera), cameraOnline: camera.online)),
              ),
            ],
          ),
        if (demo.live) ...[
          Field(
            label: tr.cameraViewAngleDegrees,
            icon: Icons.photo_camera_outlined,
            hint: tr.topToBottomOfThePicture,
            initial: _angle,
            keyboard: TextInputType.number,
            onChanged: (v) => _angle = v,
          ),
          Text(
            tr.viewAngleHelp,
            style: body(12, color: C.violetSoft),
          ),
          SoftButton(
            tr.saveAngle,
            onTap: () async {
              final a = double.tryParse(_angle.trim());
              if (a == null) return toast(context, tr.enterTheAngleInDegrees);
              if (await serverCall(context, () => live!.setViewAngle(camera, a)) && context.mounted) {
                toast(context, tr.savedNewWalksWillUseIt);
              }
            },
          ),
        ],
        RowsCard(
          rows: [
            RowTile(
              leading: const IconBox(Icons.help_outline_rounded, bg: C.lilac, color: C.violetLink),
              title: tr.cameraNotWorking,
              onTap: () => go(context, const CameraHelpScreen()),
            ),
            RowTile(
              leading: const IconBox(Icons.delete_outline_rounded, bg: C.redTint, color: C.redAction),
              title: tr.removeCamera,
              color: C.redAction,
              onTap: () async {
                if (await confirm(context, tr.removeCamera2, tr.newWalksWillNotBeSeen, tr.remove)) {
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
      title: tr.addACamera,
      children: [
        CardBox(
          child: Text(
            say(tr.plugTheCameraInNearWhere),
            style: body(14, color: C.inkSoft),
          ),
        ),
        Field(
          label: tr.cameraName,
          icon: Icons.videocam_outlined,
          hint: tr.eGLivingRoomCamera,
          onChanged: (v) => _name = v,
        ),
        Field(label: tr.place, icon: Icons.place_outlined, hint: tr.eGLivingRoom, onChanged: (v) => _place = v),
        SoftButton(
          tr.addCamera,
          onTap: () async {
            if (_name.trim().isEmpty) return toast(context, tr.giveTheCameraANameFirst);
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
      title: tr.addAFamilyMember,
      children: [
        Text(
          tr.addFamilyHelp,
          style: body(13, color: C.violetSoft),
        ),
        Field(
          label: tr.email,
          icon: Icons.mail_outline_rounded,
          hint: tr.nameExampleCom,
          keyboard: TextInputType.emailAddress,
          onChanged: (v) => _email = v,
        ),
        if (_problem != null) Text(_problem!, style: body(13, weight: FontWeight.w600, color: C.redAction)),
        SoftButton(
          tr.addToFamily,
          onTap: () async {
            final email = _email.trim();
            if (!email.contains('@')) return setState(() => _problem = tr.enterAnEmailAddress);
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
            toast(context, tr.addedToYourFamily);
            Navigator.pop(context);
          },
        ),
        if (!demo.live) Text(tr.noOneIsAddedInThis, style: body(12, color: C.muted)),
      ],
    );
  }
}

/// The sentence for a refused Add a family member (U40).
String addMemberProblem(ApiException e, String email) => switch (e.status) {
      404 => tr.noAccountYet(email),
      409 => tr.theyAreAlreadyInYourFamily,
      _ => e.describe(),
    };

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  static Map<double, String> get sizes => {1.0: tr.standard, 1.15: tr.large, 1.3: tr.largest};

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
          title: tr.settings,
          children: [
            Section(
              tr.alerts,
              child: RowsCard(
                rows: [
                  sw('push', Icons.notifications_none_rounded, C.lilac, C.violetLink, tr.alertsOnThisPhone),
                  sw('red', Icons.person_rounded, C.redTint, C.redInk, say(tr.checkOnHim), tr.bigSwayOnAWalk),
                  sw('yellow', Icons.priority_high_rounded, C.yellowTint, C.yellowInk, tr.walkingChanged, tr.dailyCheck),
                  sw('grey', Icons.videocam_off_outlined, C.greyTint, C.greyInk, tr.cameraOff, demo.cameraOffAfterText),
                ],
              ),
            ),
            Section(
              tr.display,
              child: RowsCard(
                rows: [
                  row(Icons.language_rounded, C.skyTint, C.link, tr.language, () => _language(context), value: languages[language.value]),
                  row(
                    Icons.text_fields_rounded,
                    C.skyTint,
                    C.link,
                    tr.textSize,
                    () => _textSize(context),
                    value: sizes[demo.textScale],
                  ),
                ],
              ),
            ),
            Section(
              tr.privacy,
              child: RowsCard(
                rows: [
                  // recordings follow the server's retention, the same for every walk (docs/app-issues.md U41)
                  RowTile(
                    leading: const IconBox(Icons.videocam_outlined, bg: C.greenTint, color: C.greenInk),
                    title: tr.walkRecordings,
                    subtitle: demo.retentionText,
                  ),
                  row(Icons.shield_outlined, C.greenTint, C.greenInk, tr.howYourDataIsUsed, () {
                    go(context, const _PrivacyScreen());
                  }),
                ],
              ),
            ),
            Section(
              tr.account,
              child: RowsCard(
                rows: [
                  row(Icons.lock_outline_rounded, C.lilac, C.violetLink, tr.changePassword, () {
                    go(context, const ChangePasswordScreen());
                  }),
                  row(Icons.delete_outline_rounded, C.redTint, C.redAction, tr.deleteAccount, () async {
                    if (await confirm(
                      context,
                      tr.deleteAccount2,
                      tr.yourAccountAndWalkHistoryWill,
                      tr.delete,
                    )) {
                      if (context.mounted) fadeTo(context, const LoginScreen());
                    }
                  }, color: C.redAction),
                ],
              ),
            ),
            Section(
              tr.about,
              child: RowsCard(
                rows: [
                  RowTile(
                    leading: const IconBox(Icons.info_outline_rounded, bg: C.skyTint, color: C.link),
                    title: tr.aboutTheseResults,
                    onTap: () => go(context, const AboutScreen()),
                  ),
                  RowTile(
                    leading: IconBox(Icons.smartphone_rounded, bg: C.greyTint, color: C.greyInk),
                    title: tr.appVersion,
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
    _sheet(context, tr.language, [
      for (final e in languages.entries)
        ListTile(
          title: Text(e.value, style: body(15, weight: FontWeight.w600)),
          trailing: e.key == language.value ? const Icon(Icons.check_rounded, color: C.violetLink) : null,
          onTap: () {
            Navigator.pop(context);
            if (live != null) {
              live!.setLanguage(e.key); // also kept on the account, for alerts and pushes (LG-02, LG-05)
            } else {
              chooseLanguage(e.key);
            }
          },
        ),
    ]);
  }

  void _textSize(BuildContext context) {
    _sheet(context, tr.textSize, [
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
      title: tr.changePassword,
      children: [
        Field(
          label: tr.currentPassword,
          icon: Icons.lock_outline_rounded,
          hint: tr.yourPassword,
          password: true,
          onChanged: (v) => _old = v,
        ),
        Field(
          label: tr.newPassword,
          icon: Icons.lock_outline_rounded,
          hint: tr.atLeast8Characters,
          password: true,
          onChanged: (v) => _new = v,
        ),
        Field(
          label: tr.newPasswordAgain,
          icon: Icons.lock_outline_rounded,
          hint: tr.typeItAgain,
          password: true,
          onChanged: (v) => _again = v,
        ),
        SoftButton(
          tr.changePassword,
          onTap: () async {
            if (_old.isEmpty) return toast(context, tr.enterYourCurrentPassword);
            if (_new.length < 8) return toast(context, tr.useAtLeast8Characters);
            if (_new != _again) return toast(context, tr.theTwoNewPasswordsDoNot);
            final l = live;
            if (l == null) {
              toast(context, tr.nothingIsSavedInThisSample);
              return Navigator.pop(context);
            }
            // docs/app-issues.md U49: really changed on the server now
            if (!await serverCall(context, () => l.session.api.changePassword(_old, _new))) return;
            if (!context.mounted) return;
            toast(context, tr.passwordChanged);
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
      title: tr.howYourDataIsUsed,
      lines: [
        tr.eachWalkIsRecordedByThe,
        tr.walkRecordingsText(demo.retentionText.toLowerCase()),
        tr.onlyFamilyOnThisAccountCan,
      ],
    );
  }
}

class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return InfoScreen(
      title: tr.aboutTheseResults,
      lines: [
        say(tr.theAppLooksForChangesIn),
        tr.itIsNotADiagnosisIt,
        tr.numbersThatStartWithAboutAre,
      ],
    );
  }
}
