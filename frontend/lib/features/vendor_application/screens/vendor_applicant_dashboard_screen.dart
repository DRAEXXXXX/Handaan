import 'package:flutter/material.dart';

import '../../../core/models/vendor_application.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../dashboard/screens/dashboard_screen.dart';
import '../../profile/screens/profile_screen.dart';
import 'vendor_application_screen.dart';

/// Minimal dashboard for verified customers who have an active or submitted
/// vendor onboarding application awaiting review or revision.
class VendorApplicantDashboardScreen extends StatelessWidget {
  const VendorApplicantDashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: AppSession.instance,
      builder: (context, _) {
        final session = AppSession.instance;
        final user = session.currentUser;
        final app = session.currentVendorApplication;
        final status =
            app?.status ??
            VendorApplicationStatus.fromString(user?.vendorApplicationStatus);

        final (badgeBg, badgeFg) = switch (status) {
          VendorApplicationStatus.approved => (
            AppColors.successLight,
            AppColors.success,
          ),
          VendorApplicationStatus.rejected => (
            AppColors.errorLight,
            AppColors.error,
          ),
          VendorApplicationStatus.submitted ||
          VendorApplicationStatus.underReview ||
          VendorApplicationStatus.requiresAdditionalInfo => (
            AppColors.warningLight,
            AppColors.warning,
          ),
          VendorApplicationStatus.draft ||
          VendorApplicationStatus.notApplied => (
            AppColors.secondaryLight,
            AppColors.secondary,
          ),
        };

        return Scaffold(
          appBar: AppBar(
            title: const Text('Vendor Applicant Dashboard'),
            actions: const [AppDrawerMenuButton()],
          ),
          endDrawer: buildRoleNavigationDrawer(
            context,
            activeItemId: 'vendor_applicant_dashboard',
          ),
          body: SafeArea(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(20),
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 620),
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
                                  Container(
                                    padding: const EdgeInsets.all(10),
                                    decoration: BoxDecoration(
                                      color: AppColors.warningLight,
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                    child: const Icon(
                                      Icons.assignment_ind_outlined,
                                      color: AppColors.warning,
                                      size: 24,
                                    ),
                                  ),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          user?.fullName.isNotEmpty == true
                                              ? user!.fullName
                                              : 'Vendor Applicant',
                                          style: const TextStyle(
                                            fontSize: 18,
                                            fontWeight: FontWeight.w700,
                                            color: AppColors.textPrimary,
                                          ),
                                        ),
                                        if (user?.email.isNotEmpty == true)
                                          Text(
                                            user!.email,
                                            style: const TextStyle(
                                              fontSize: 13,
                                              color: AppColors.textSecondary,
                                            ),
                                          ),
                                      ],
                                    ),
                                  ),
                                  Container(
                                    padding: const EdgeInsets.symmetric(
                                      horizontal: 10,
                                      vertical: 5,
                                    ),
                                    decoration: BoxDecoration(
                                      color: badgeBg,
                                      borderRadius: BorderRadius.circular(20),
                                      border: Border.all(
                                        color: badgeFg.withValues(alpha: 0.35),
                                      ),
                                    ),
                                    child: Text(
                                      status.label,
                                      style: TextStyle(
                                        fontSize: 11.5,
                                        fontWeight: FontWeight.w700,
                                        color: badgeFg,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 16),
                              const Divider(),
                              const SizedBox(height: 14),
                              Text(
                                _statusSummary(status, app?.rejectionReason),
                                style: const TextStyle(
                                  fontSize: 13.5,
                                  height: 1.45,
                                  color: AppColors.textSecondary,
                                ),
                              ),
                              if (app != null &&
                                  app.serviceCategories.isNotEmpty) ...[
                                const SizedBox(height: 14),
                                const Text(
                                  'Submitted Service Categories',
                                  style: TextStyle(
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w700,
                                    color: AppColors.textMuted,
                                  ),
                                ),
                                const SizedBox(height: 8),
                                Wrap(
                                  spacing: 8,
                                  runSpacing: 8,
                                  children: app.serviceCategories
                                      .map(
                                        (cat) => Chip(
                                          label: Text(cat),
                                          backgroundColor:
                                              AppColors.primaryLight,
                                          labelStyle: const TextStyle(
                                            fontSize: 12,
                                            fontWeight: FontWeight.w600,
                                            color: AppColors.primary,
                                          ),
                                          side: BorderSide.none,
                                          visualDensity: VisualDensity.compact,
                                        ),
                                      )
                                      .toList(),
                                ),
                              ],
                              const SizedBox(height: 18),
                              Wrap(
                                spacing: 10,
                                runSpacing: 10,
                                children: [
                                  ElevatedButton.icon(
                                    style: ElevatedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const VendorApplicationScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.description_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Vendor Application'),
                                  ),
                                  OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) => const ProfileScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.person_outline,
                                      size: 18,
                                    ),
                                    label: const Text('Customer Profile'),
                                  ),
                                  OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const DashboardScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.storefront_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Marketplace Home'),
                                  ),
                                ],
                              ),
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

  String _statusSummary(
    VendorApplicationStatus status,
    String? rejectionReason,
  ) {
    return switch (status) {
      VendorApplicationStatus.submitted =>
        'Your vendor onboarding application has been submitted and is queued for administrative review.',
      VendorApplicationStatus.underReview =>
        'Your vendor onboarding application is currently under review by a Handaan System Administrator.',
      VendorApplicationStatus.requiresAdditionalInfo =>
        rejectionReason != null && rejectionReason.isNotEmpty
            ? 'Additional information requested: $rejectionReason'
            : 'A reviewer requested additional information for your vendor application.',
      VendorApplicationStatus.rejected =>
        rejectionReason != null && rejectionReason.isNotEmpty
            ? 'Your vendor application was rejected: $rejectionReason'
            : 'Your vendor application was rejected. Review your submission details and reapply.',
      VendorApplicationStatus.draft =>
        'Your vendor application draft is in progress. Complete all five steps to submit for review.',
      VendorApplicationStatus.approved =>
        'Your vendor application has been approved.',
      VendorApplicationStatus.notApplied =>
        'No vendor application has been submitted yet.',
    };
  }
}
