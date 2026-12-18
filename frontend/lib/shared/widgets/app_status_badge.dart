import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

/// Semantic color tone for [AppStatusBadge].
enum AppBadgeTone { success, warning, error, info, neutral }

/// Unified status pill reusable across customer, vendor, and administrative UI.
class AppStatusBadge extends StatelessWidget {
  const AppStatusBadge({
    super.key,
    required this.label,
    required this.tone,
    this.icon,
  });

  /// Builds a styled pill directly from a raw backend/Firestore status string.
  factory AppStatusBadge.fromStatus(String status, {Key? key, IconData? icon}) {
    final normalized = status.trim().toLowerCase();
    final (label, tone) = switch (normalized) {
      'approved' ||
      'active' ||
      'accepted' ||
      'restored' ||
      'success' ||
      'paid' ||
      'completed' => (_formatStatus(normalized), AppBadgeTone.success),
      'rejected' ||
      'suspended' ||
      'cancelled' ||
      'expired' ||
      'failed' ||
      'critical' ||
      'high' => (_formatStatus(normalized), AppBadgeTone.error),
      'under_review' ||
      'submitted' ||
      'pending' ||
      'requires_additional_information' ||
      'attempt' ||
      'medium' => (_formatStatus(normalized), AppBadgeTone.warning),
      'info' || 'low' || 'draft' => (_formatStatus(normalized), AppBadgeTone.info),
      _ => (_formatStatus(normalized), AppBadgeTone.neutral),
    };

    return AppStatusBadge(key: key, label: label, tone: tone, icon: icon);
  }

  final String label;
  final AppBadgeTone tone;
  final IconData? icon;

  static String _formatStatus(String raw) {
    if (raw == 'requires_additional_information') return 'Needs Info';
    if (raw == 'not_submitted') return 'Not Submitted';
    if (raw == 'not_applied') return 'Not Applied';
    return raw
        .split('_')
        .where((s) => s.isNotEmpty)
        .map((s) => s[0].toUpperCase() + s.substring(1))
        .join(' ');
  }

  @override
  Widget build(BuildContext context) {
    final (background, foreground) = switch (tone) {
      AppBadgeTone.success => (AppColors.successLight, AppColors.success),
      AppBadgeTone.warning => (AppColors.warningLight, AppColors.warning),
      AppBadgeTone.error => (AppColors.errorLight, AppColors.error),
      AppBadgeTone.info => (AppColors.primaryLight, AppColors.primary),
      AppBadgeTone.neutral => (AppColors.secondaryLight, AppColors.secondary),
    };

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: foreground.withValues(alpha: 0.3)),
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
              fontSize: 11.5,
              fontWeight: FontWeight.w700,
              color: foreground,
            ),
          ),
        ],
      ),
    );
  }
}
