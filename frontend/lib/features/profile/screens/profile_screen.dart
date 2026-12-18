import 'package:flutter/material.dart';

import '../../../core/models/user_account.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_status_badge.dart';
import '../../../shared/widgets/app_submit_button.dart';
import '../../auth/screens/sign_in_screen.dart';
import 'verify_account_screen.dart';

/// Authenticated customer profile screen displaying persisted account data,
/// verification status badge, and the "Verify Account" action.
class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: AppSession.instance,
      builder: (context, _) {
        final session = AppSession.instance;
        final user = session.currentUser;
        final verification = session.currentVerification;

        if (!session.isAuthenticated || user == null) {
          return Scaffold(
            appBar: AppBar(
              title: const Text('Profile'),
              actions: const [AppDrawerMenuButton()],
            ),
            endDrawer: buildRoleNavigationDrawer(
              context,
              activeItemId: 'profile',
            ),
            body: Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Text(
                      'Please sign in and complete two-factor authentication to view your profile.',
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 16),
                    ElevatedButton(
                      style: ElevatedButton.styleFrom(
                        minimumSize: const Size(180, 46),
                      ),
                      onPressed: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => const SignInScreen(),
                          ),
                        );
                      },
                      child: const Text('Sign In'),
                    ),
                  ],
                ),
              ),
            ),
          );
        }

        final canSubmitOrResubmitVerification =
            user.verificationStatus == VerificationStatus.notSubmitted ||
            user.verificationStatus == VerificationStatus.rejected ||
            user.verificationStatus ==
                VerificationStatus.requiresAdditionalInfo;

        return Scaffold(
          appBar: AppBar(
            title: const Text('Profile'),
            actions: [
              IconButton(
                onPressed: () => AppSession.instance.refreshAccountRecords(),
                icon: const Icon(Icons.refresh_rounded),
                tooltip: 'Refresh Profile',
              ),
              const AppDrawerMenuButton(),
            ],
          ),
          endDrawer: buildRoleNavigationDrawer(
            context,
            activeItemId: 'profile',
          ),
          body: RefreshIndicator(
            onRefresh: () => AppSession.instance.refreshAccountRecords(),
            child: SingleChildScrollView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(20),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 540),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(20),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                CircleAvatar(
                                  radius: 28,
                                  backgroundColor: AppColors.primaryLight,
                                  child: Text(
                                    user.firstName.isNotEmpty
                                        ? user.firstName[0].toUpperCase()
                                        : 'H',
                                    style: const TextStyle(
                                      fontSize: 22,
                                      fontWeight: FontWeight.w700,
                                      color: AppColors.primary,
                                    ),
                                  ),
                                ),
                                const SizedBox(width: 14),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        user.fullName,
                                        style: const TextStyle(
                                          fontSize: 18,
                                          fontWeight: FontWeight.w700,
                                          color: AppColors.textPrimary,
                                        ),
                                      ),
                                      const SizedBox(height: 2),
                                      Text(
                                        '@${user.username} • ${user.role.value.toUpperCase()}',
                                        style: const TextStyle(
                                          fontSize: 13,
                                          color: AppColors.textMuted,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                AppStatusBadge.fromStatus(
                                  user.verificationStatus.value,
                                ),
                              ],
                            ),
                            const SizedBox(height: 18),
                            const Divider(),
                            const SizedBox(height: 14),
                            _InfoRow(
                              icon: Icons.email_outlined,
                              label: 'Email Address',
                              value: user.email,
                            ),
                            const SizedBox(height: 10),
                            _InfoRow(
                              icon: Icons.verified_outlined,
                              label: 'Account Status',
                              value: user.accountStatus.toUpperCase(),
                            ),
                            if (verification?.identificationDocumentReference !=
                                null) ...[
                              const SizedBox(height: 10),
                              _InfoRow(
                                icon: Icons.lock_outline,
                                label: 'KYC Submission',
                                value:
                                    'Submitted (${verification!.identificationDocumentReference!.fileName})',
                              ),
                              if (verification
                                  .identificationDocumentReference!
                                  .storagePath
                                  .startsWith('http')) ...[
                                const SizedBox(height: 10),
                                Row(
                                  children: [
                                    _NetworkThumbnail(
                                      label: 'Valid ID',
                                      imageUrl: verification
                                          .identificationDocumentReference!
                                          .storagePath,
                                    ),
                                    if (verification.faceVerificationReference !=
                                            null &&
                                        verification.faceVerificationReference!
                                            .storagePath
                                            .startsWith('http')) ...[
                                      const SizedBox(width: 12),
                                      _NetworkThumbnail(
                                        label: 'Face Scan',
                                        imageUrl: verification
                                            .faceVerificationReference!
                                            .storagePath,
                                      ),
                                    ],
                                  ],
                                ),
                              ],
                            ],
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: 18),
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(20),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'Account Verification',
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.w700,
                                color: AppColors.textPrimary,
                              ),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              _statusDescription(
                                user.verificationStatus,
                                verification?.rejectionReason,
                              ),
                              style: const TextStyle(
                                fontSize: 13.5,
                                height: 1.45,
                                color: AppColors.textSecondary,
                              ),
                            ),
                            if (verification?.submittedAt != null) ...[
                              const SizedBox(height: 10),
                              _InfoRow(
                                icon: Icons.schedule_outlined,
                                label: 'Last Submitted',
                                value: _formatDateTime(
                                  verification!.submittedAt!,
                                ),
                              ),
                            ],
                            if (verification?.reviewedAt != null) ...[
                              const SizedBox(height: 10),
                              _InfoRow(
                                icon: Icons.fact_check_outlined,
                                label: 'Last Reviewed',
                                value: _formatDateTime(
                                  verification!.reviewedAt!,
                                ),
                              ),
                            ],
                            if (verification?.rejectionReason != null &&
                                verification!.rejectionReason!.isNotEmpty) ...[
                              const SizedBox(height: 12),
                              Container(
                                width: double.infinity,
                                padding: const EdgeInsets.all(12),
                                decoration: BoxDecoration(
                                  color: AppColors.warningLight,
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(
                                    color: AppColors.warning.withValues(
                                      alpha: 0.35,
                                    ),
                                  ),
                                ),
                                child: Text(
                                  'Reviewer Feedback: ${verification.rejectionReason!}',
                                  style: const TextStyle(
                                    fontSize: 13,
                                    height: 1.4,
                                    color: AppColors.warning,
                                  ),
                                ),
                              ),
                            ],
                            if (canSubmitOrResubmitVerification) ...[
                              const SizedBox(height: 16),
                              AppSubmitButton(
                                label: user.verificationStatus ==
                                        VerificationStatus.notSubmitted
                                    ? 'Verify Account'
                                    : 'Resubmit Verification',
                                onPressed: () {
                                  Navigator.of(context).push(
                                    MaterialPageRoute(
                                      builder: (_) =>
                                          const VerifyAccountScreen(),
                                    ),
                                  );
                                },
                              ),
                            ] else if (!user.isVerifiedCustomer) ...[
                              const SizedBox(height: 14),
                              Container(
                                width: double.infinity,
                                padding: const EdgeInsets.all(12),
                                decoration: BoxDecoration(
                                  color: AppColors.primaryLight,
                                  borderRadius: BorderRadius.circular(10),
                                ),
                                child: const Text(
                                  'Submission is currently locked while an administrator reviews your verification documents.',
                                  style: TextStyle(
                                    fontSize: 12.5,
                                    color: AppColors.primary,
                                  ),
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          ),
        );
      },
    );
  }

  String _formatDateTime(DateTime dt) {
    final local = dt.toLocal();
    final month = local.month.toString().padLeft(2, '0');
    final day = local.day.toString().padLeft(2, '0');
    final hour = local.hour.toString().padLeft(2, '0');
    final min = local.minute.toString().padLeft(2, '0');
    return '${local.year}-$month-$day $hour:$min';
  }

  String _statusDescription(
    VerificationStatus status,
    String? rejectionReason,
  ) {
    return switch (status) {
      VerificationStatus.notSubmitted =>
        'Verify your identity by submitting your residential address, dual contact numbers, billing address, valid government ID, and face scan.',
      VerificationStatus.submitted =>
        'Your verification application has been submitted and is queued for review. Sensitive details are encrypted at rest.',
      VerificationStatus.underReview =>
        'Your submitted identity documents are currently under review by our verification team.',
      VerificationStatus.requiresAdditionalInfo =>
        rejectionReason != null && rejectionReason.isNotEmpty
            ? 'Additional information requested: $rejectionReason. Please update and resubmit your verification details.'
            : 'Additional information was requested for your verification. Please update and resubmit your details.',
      VerificationStatus.approved =>
        'Your customer account is verified. You can now perform verified transactions and apply as a vendor in Settings.',
      VerificationStatus.rejected =>
        rejectionReason != null && rejectionReason.isNotEmpty
            ? 'Your verification was rejected: $rejectionReason. Please review and resubmit your details.'
            : 'Your verification was rejected. Please review and resubmit your details.',
    };
  }
}

class _InfoRow extends StatelessWidget {
  const _InfoRow({
    required this.icon,
    required this.label,
    required this.value,
  });

  final IconData icon;
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 18, color: AppColors.textMuted),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                label,
                style: const TextStyle(
                  fontSize: 12,
                  color: AppColors.textMuted,
                ),
              ),
              const SizedBox(height: 1),
              Text(
                value,
                style: const TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w500,
                  color: AppColors.textPrimary,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _NetworkThumbnail extends StatelessWidget {
  const _NetworkThumbnail({
    required this.label,
    required this.imageUrl,
  });

  final String label;
  final String imageUrl;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: const TextStyle(
              fontSize: 11.5,
              color: AppColors.textMuted,
            ),
          ),
          const SizedBox(height: 4),
          ClipRRect(
            borderRadius: BorderRadius.circular(8),
            child: Container(
              height: 68,
              width: double.infinity,
              decoration: BoxDecoration(
                color: AppColors.background,
                border: Border.all(color: AppColors.border),
              ),
              child: Image.network(
                imageUrl,
                fit: BoxFit.cover,
                loadingBuilder: (context, child, progress) {
                  if (progress == null) return child;
                  return const Center(
                    child: CircularProgressIndicator(
                      strokeWidth: 2,
                      color: AppColors.primary,
                    ),
                  );
                },
                errorBuilder: (_, _, _) => const Center(
                  child: Icon(
                    Icons.broken_image_outlined,
                    size: 20,
                    color: AppColors.textMuted,
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
