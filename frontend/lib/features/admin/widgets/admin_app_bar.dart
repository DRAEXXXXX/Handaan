import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/handaan_logo.dart';
import '../models/admin_model.dart';

/// Shared AppBar for Super Admin and System Admin screens with a trailing
/// right-side hamburger button opening [Scaffold.endDrawer].
class AdminAppBar extends StatelessWidget implements PreferredSizeWidget {
  const AdminAppBar({
    super.key,
    required this.title,
    this.role,
    this.actions,
    this.showMenuButton = true,
    this.onMenuPressed,
  });

  final String title;
  final AdminRole? role;
  final List<Widget>? actions;
  final bool showMenuButton;
  final VoidCallback? onMenuPressed;

  @override
  Size get preferredSize => const Size.fromHeight(kToolbarHeight);

  @override
  Widget build(BuildContext context) {
    return AppBar(
      automaticallyImplyLeading: Navigator.of(context).canPop(),
      title: Row(
        children: [
          const HandaanLogo(size: 28),
          const SizedBox(width: 10),
          Flexible(
            child: Text(
              title,
              overflow: TextOverflow.ellipsis,
            ),
          ),
          if (role != null) ...[
            const SizedBox(width: 8),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
              decoration: BoxDecoration(
                color: role == AdminRole.superAdmin
                    ? AppColors.secondaryLight
                    : AppColors.primaryLight,
                borderRadius: BorderRadius.circular(20),
                border: Border.all(
                  color: role == AdminRole.superAdmin
                      ? AppColors.secondary.withValues(alpha: 0.4)
                      : AppColors.primary.withValues(alpha: 0.4),
                ),
              ),
              child: Text(
                role!.label,
                style: TextStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.w700,
                  color: role == AdminRole.superAdmin
                      ? AppColors.secondary
                      : AppColors.primary,
                ),
              ),
            ),
          ],
        ],
      ),
      actions: [
        ...?actions,
        if (showMenuButton) AppDrawerMenuButton(onPressed: onMenuPressed),
      ],
    );
  }
}
