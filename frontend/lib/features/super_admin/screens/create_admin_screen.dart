import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../admin/models/admin_invitation_model.dart';
import '../../admin/models/admin_model.dart';
import '../../admin/services/admin_invitation_service.dart';
import '../../admin/widgets/admin_app_bar.dart';
import '../../admin/widgets/admin_navigation_drawer.dart';
import '../widgets/admin_invitation_form.dart';

/// Super Admin screen to create a System Admin invitation.
class CreateAdminScreen extends StatefulWidget {
  const CreateAdminScreen({super.key});

  @override
  State<CreateAdminScreen> createState() => _CreateAdminScreenState();
}

class _CreateAdminScreenState extends State<CreateAdminScreen> {
  final _invitationService = AdminInvitationService();
  AdminInvitation? _createdInvitation;

  Future<void> _submit({
    required String firstName,
    required String surname,
    required String email,
  }) async {
    final invitation = await _invitationService.createAdminInvitation(
      firstName: firstName,
      surname: surname,
      email: email,
    );
    if (!mounted) return;
    setState(() => _createdInvitation = invitation);
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('Invitation created for ${invitation.email}')),
    );
  }

  @override
  Widget build(BuildContext context) {
    final admin = AppSession.instance.currentAdmin;

    return Scaffold(
      appBar: AdminAppBar(
        title: 'Create System Admin',
        role: admin?.role ?? AdminRole.superAdmin,
      ),
      endDrawer: AdminNavigationDrawer(
        admin: admin,
        currentRoute: 'create_admin',
        onSignOut: () => AppSession.instance.signOut(),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 520),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Invite System Administrator',
                          style: TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimary,
                          ),
                        ),
                        const SizedBox(height: 4),
                        const Text(
                          'System Admin privileges activate only after the recipient accepts this invitation and sets their password.',
                          style: TextStyle(
                            fontSize: 13.5,
                            color: AppColors.textSecondary,
                          ),
                        ),
                        const SizedBox(height: 18),
                        AdminInvitationForm(onSubmit: _submit),
                      ],
                    ),
                  ),
                ),
                if (_createdInvitation != null) ...[
                  const SizedBox(height: 16),
                  Card(
                    color: AppColors.accentLight,
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Invitation Issued',
                            style: TextStyle(
                              fontWeight: FontWeight.w700,
                              color: AppColors.primary,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text('Email: ${_createdInvitation!.email}'),
                          Text(
                            'Invitation ID: ${_createdInvitation!.invitationId}',
                          ),
                          if (_createdInvitation!.setupToken != null)
                            SelectableText(
                              'One-time Setup Token: ${_createdInvitation!.setupToken}',
                              style: const TextStyle(
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
