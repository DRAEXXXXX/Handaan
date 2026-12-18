import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';

/// Shared status pill for administrative queues, invitations, and accounts.
class AdminStatusBadge extends StatelessWidget {
  const AdminStatusBadge({
    super.key,
    required this.status,
  });

  final String status;

  @override
  Widget build(BuildContext context) {
    final normalized = status.toLowerCase();
    final (label, bg, fg) = switch (normalized) {
      'approved' || 'active' || 'accepted' => (
          _formatLabel(normalized),
          AppColors.successLight,
          AppColors.success,
        ),
      'rejected' || 'suspended' || 'cancelled' || 'expired' => (
          _formatLabel(normalized),
          AppColors.errorLight,
          AppColors.error,
        ),
      'under_review' ||
      'submitted' ||
      'pending' ||
      'requires_additional_information' => (
          _formatLabel(normalized),
          AppColors.warningLight,
          AppColors.warning,
        ),
      _ => (
          _formatLabel(normalized),
          AppColors.secondaryLight,
          AppColors.secondary,
        ),
    };

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: fg.withValues(alpha: 0.35)),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 11.5,
          fontWeight: FontWeight.w700,
          color: fg,
        ),
      ),
    );
  }

  String _formatLabel(String raw) {
    if (raw == 'requires_additional_information') return 'Needs Info';
    return raw
        .split('_')
        .where((s) => s.isNotEmpty)
        .map((s) => s[0].toUpperCase() + s.substring(1))
        .join(' ');
  }
}
