import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../admin/models/admin_model.dart';
import '../../admin/widgets/admin_status_badge.dart';

/// Card displaying an administrator account with suspend/reactivate actions.
class AdminAccountCard extends StatelessWidget {
  const AdminAccountCard({
    super.key,
    required this.account,
    this.onToggleStatus,
  });

  final AdminAccount account;
  final VoidCallback? onToggleStatus;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        account.fullName.isNotEmpty
                            ? account.fullName
                            : account.email,
                        style: const TextStyle(
                          fontSize: 15.5,
                          fontWeight: FontWeight.w700,
                          color: AppColors.textPrimary,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        '${account.email} • ${account.role.label}',
                        style: const TextStyle(
                          fontSize: 13,
                          color: AppColors.textSecondary,
                        ),
                      ),
                    ],
                  ),
                ),
                AdminStatusBadge(status: account.status.value),
              ],
            ),
            if (!account.isSuperAdmin && onToggleStatus != null) ...[
              const SizedBox(height: 12),
              Align(
                alignment: Alignment.centerRight,
                child: OutlinedButton(
                  onPressed: onToggleStatus,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: account.isActive
                        ? AppColors.error
                        : AppColors.primary,
                    minimumSize: const Size(120, 38),
                  ),
                  child: Text(account.isActive ? 'Suspend' : 'Reactivate'),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
