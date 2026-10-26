import 'package:flutter/material.dart';

import '../api/models.dart';
import '../labels.dart';
import '../session.dart';
import '../theme.dart';
import '../widgets.dart';
import 'auth_screens.dart';
import 'home_shell.dart' show initials;
import 'rows.dart';
import 'settings_screen.dart';
import 'upload_screen.dart';

/// Profile and settings as one grouped list (iOS Settings style): you, the monitored person,
/// the cameras, preferences, log out. The prototype's "alert threshold" and "email reports" are
/// not here: the alert rules are fixed design choices and the server sends no email.
class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final me = session.member;
    final person = session.selected;
    final c = context.colors;
    void push(Widget page) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => page));
    return Scaffold(
      body: SafeArea(
        bottom: false,
        child: ListView(
          padding: pagePadding,
          children: [
            const LargeTitle('Profile'),
            Panel(
              onTap: () => push(const EditProfileScreen()),
              child: Row(
                children: [
                  CircleAvatar(
                    radius: 30,
                    backgroundColor: c.primary,
                    child: Text(
                      initials(me?.fullName ?? ''),
                      style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: Colors.white),
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(me?.fullName ?? '', style: context.text.titleLarge),
                        const SizedBox(height: 2),
                        Text(
                          [me?.email, me?.relationship].whereType<String>().where((s) => s.isNotEmpty).join(', '),
                          style: context.text.bodySmall,
                        ),
                      ],
                    ),
                  ),
                  Icon(Icons.chevron_right_rounded, color: c.inkMuted.withValues(alpha: 0.7)),
                ],
              ),
            ),
            if (person != null) ...[
              const SectionHeader('Monitored person'),
              Grouped(
                children: [
                  ListRow(
                    icon: Icons.elderly_rounded,
                    iconColor: c.walking,
                    title: person.fullName,
                    subtitle: _personLine(person),
                    onTap: () => push(EditElderlyScreen(elderly: person)),
                  ),
                  ListRow(
                    icon: Icons.group_add_rounded,
                    iconColor: c.baseline,
                    title: 'Share with a family member',
                    onTap: () => shareElderly(context, person),
                  ),
                  ListRow(
                    icon: Icons.person_add_alt_1_rounded,
                    iconColor: c.baseline,
                    title: 'Add another person',
                    onTap: () => push(const AddElderlyScreen()),
                  ),
                ],
              ),
              SectionHeader(
                'Cameras',
                action: 'Manage',
                onAction: () => push(CamerasScreen(elderly: person)),
              ),
              Loader<List<Device>>(
                reloadKey: session.revision,
                load: () => session.api.devices(person.id),
                builder: (context, devices, _) => Grouped(
                  children: devices.isEmpty
                      ? [
                          ListRow(
                            icon: Icons.add_rounded,
                            iconColor: c.device,
                            title: 'Register a camera',
                            onTap: () => push(CamerasScreen(elderly: person)),
                          ),
                        ]
                      : [
                          for (final d in devices)
                            DeviceRow(
                              device: d,
                              onTap: () => push(CamerasScreen(elderly: person)),
                            ),
                        ],
                ),
              ),
            ],
            const SectionHeader('Settings'),
            Grouped(
              children: [
                const NotificationSwitchRow(),
                ListRow(
                  icon: Icons.upload_file_rounded,
                  iconColor: c.walking,
                  title: 'Upload a walk video',
                  onTap: () => push(const UploadScreen()),
                ),
                ListRow(
                  icon: Icons.info_outline_rounded,
                  iconColor: c.inkMuted,
                  title: 'About these results',
                  onTap: () => showAbout(context),
                ),
              ],
            ),
            const SizedBox(height: 24),
            Grouped(
              children: [
                ListRow(
                  title: 'Log out',
                  destructive: true,
                  chevron: false,
                  onTap: () async {
                    if (await confirm(
                      context,
                      title: 'Log out?',
                      body: 'You will need your password to log in again.',
                      action: 'Log out',
                    )) {
                      await session.signOut();
                    }
                  },
                ),
              ],
            ),
            const SizedBox(height: 16),
            Text(notADiagnosis, textAlign: TextAlign.center, style: context.text.bodySmall),
          ],
        ),
      ),
    );
  }

  String _personLine(Elderly p) => [
    if (p.age != null) '${p.age} years',
    if (p.gender != null) genderLabels[p.gender] ?? p.gender!,
    if (p.heightCm != null) '${p.heightCm} cm',
  ].join(', ');
}
