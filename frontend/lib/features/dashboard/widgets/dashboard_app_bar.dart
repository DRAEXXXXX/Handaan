import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/handaan_logo.dart';
import '../../notifications/services/notification_repository.dart';
import '../../notifications/widgets/notification_bell_button.dart';

/// Top AppBar with a trailing right-side hamburger icon that opens
/// the slide-out navigation `endDrawer`.
class DashboardAppBar extends StatelessWidget implements PreferredSizeWidget {
  const DashboardAppBar({
    super.key,
    required this.isAuthenticated,
    this.onMenuPressed,
    this.notificationRepository,
  });

  final bool isAuthenticated;
  final VoidCallback? onMenuPressed;
  final NotificationRepository? notificationRepository;

  @override
  Size get preferredSize => const Size.fromHeight(kToolbarHeight);

  @override
  Widget build(BuildContext context) {
    return AppBar(
      automaticallyImplyLeading: false,
      title: Row(
        children: [
          const HandaanLogo(size: 32),
          const SizedBox(width: 10),
          const Text('Handaan'),
          const SizedBox(width: 8),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
            decoration: BoxDecoration(
              color: isAuthenticated
                  ? AppColors.accentLight
                  : AppColors.secondaryLight,
              borderRadius: BorderRadius.circular(20),
            ),
            child: Text(
              isAuthenticated ? 'Signed In' : 'Guest',
              style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w600,
                color:
                    isAuthenticated ? AppColors.primary : AppColors.secondary,
              ),
            ),
          ),
        ],
      ),
      actions: [
        if (isAuthenticated)
          NotificationBellButton(repository: notificationRepository),
        AppDrawerMenuButton(onPressed: onMenuPressed),
      ],
    );
  }
}
