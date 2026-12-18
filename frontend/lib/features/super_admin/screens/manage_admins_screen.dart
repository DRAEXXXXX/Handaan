import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../admin/models/admin_invitation_model.dart';
import '../../admin/models/admin_model.dart';
import '../../admin/services/admin_invitation_service.dart';
import '../../admin/services/admin_service.dart';
import '../../admin/widgets/admin_app_bar.dart';
import '../../admin/widgets/admin_navigation_drawer.dart';
import '../../admin/widgets/admin_status_badge.dart';
import '../widgets/admin_account_card.dart';

/// Super Admin screen to inspect administrator accounts, pending invitations,
/// suspend/reactivate System Admins, and cancel pending invitations.
class ManageAdminsScreen extends StatefulWidget {
  const ManageAdminsScreen({super.key});

  @override
  State<ManageAdminsScreen> createState() => _ManageAdminsScreenState();
}

class _ManageAdminsScreenState extends State<ManageAdminsScreen> {
  final _adminService = AdminService();
  final _invitationService = AdminInvitationService();

  bool _loading = true;
  String? _error;
  List<AdminAccount> _admins = [];
  List<AdminInvitation> _invitations = [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await _adminService.getAdminAccounts();
      if (!mounted) return;
      setState(() {
        _admins = res.administrators;
        _invitations = res.invitations;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = 'Failed to load administrators: $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _toggleStatus(AdminAccount account) async {
    final nextStatus = account.isActive
        ? AdminStatus.suspended
        : AdminStatus.active;
    try {
      await _adminService.updateAdminStatus(
        targetUid: account.uid,
        status: nextStatus,
        reason: account.isActive
            ? 'Suspended by Super Admin'
            : 'Reactivated by Super Admin',
      );
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('Failed to update status: $e')));
    }
  }

  Future<void> _cancelInvite(AdminInvitation invite) async {
    try {
      await _invitationService.cancelAdminInvitation(
        invitationId: invite.invitationId,
      );
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed to cancel invitation: $e')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final admin = AppSession.instance.currentAdmin;

    return Scaffold(
      appBar: AdminAppBar(
        title: 'Manage Administrators',
        role: admin?.role ?? AdminRole.superAdmin,
        actions: [
          IconButton(
            onPressed: _loading ? null : _load,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      endDrawer: AdminNavigationDrawer(
        admin: admin,
        currentRoute: 'manage_admins',
        onSignOut: () => AppSession.instance.signOut(),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
          ? Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Text(
                  _error!,
                  style: const TextStyle(color: AppColors.error),
                ),
              ),
            )
          : ListView(
              padding: const EdgeInsets.all(20),
              children: [
                const Text(
                  'Administrator Accounts',
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 10),
                ..._admins.map(
                  (a) => Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: AdminAccountCard(
                      account: a,
                      onToggleStatus: () => _toggleStatus(a),
                    ),
                  ),
                ),
                const SizedBox(height: 18),
                const Text(
                  'Invitations',
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 10),
                if (_invitations.isEmpty)
                  const Text(
                    'No administrative invitations found.',
                    style: TextStyle(color: AppColors.textMuted),
                  )
                else
                  ..._invitations.map(
                    (inv) => Card(
                      margin: const EdgeInsets.only(bottom: 10),
                      child: ListTile(
                        title: Text(inv.fullName),
                        subtitle: Text(inv.email),
                        trailing: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            AdminStatusBadge(status: inv.status.value),
                            if (inv.status == AdminInvitationStatus.pending)
                              IconButton(
                                icon: const Icon(
                                  Icons.cancel_outlined,
                                  color: AppColors.error,
                                ),
                                tooltip: 'Cancel Invitation',
                                onPressed: () => _cancelInvite(inv),
                              ),
                          ],
                        ),
                      ),
                    ),
                  ),
              ],
            ),
    );
  }
}
