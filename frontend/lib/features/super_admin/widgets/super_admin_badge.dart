import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';

enum SuperAdminBadgeTone { success, warning, error, info, neutral }

/// Small status pill shared by the Super Admin accounts and audit screens.
class SuperAdminBadge extends StatelessWidget {
  const SuperAdminBadge({
    super.key,
    required this.label,
    required this.tone,
    this.icon,
  });

  final String label;
  final SuperAdminBadgeTone tone;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final (background, foreground) = switch (tone) {
      SuperAdminBadgeTone.success => (
        AppColors.successLight,
        AppColors.success,
      ),
      SuperAdminBadgeTone.warning => (
        AppColors.warningLight,
        AppColors.warning,
      ),
      SuperAdminBadgeTone.error => (AppColors.errorLight, AppColors.error),
      SuperAdminBadgeTone.info => (AppColors.primaryLight, AppColors.primary),
      SuperAdminBadgeTone.neutral => (
        AppColors.secondaryLight,
        AppColors.secondary,
      ),
    };

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: foreground.withValues(alpha: 0.28)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 12, color: foreground),
            const SizedBox(width: 4),
          ],
          Text(
            label,
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w700,
              color: foreground,
            ),
          ),
        ],
      ),
    );
  }
}
