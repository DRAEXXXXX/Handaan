import 'package:flutter/material.dart';

import '../../../core/preview/marketplace_catalog_repository.dart';
import '../../../core/preview/preview_marketplace_repository.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../models/marketplace_models.dart';
import '../../reviews_support/screens/vendor_reviews_screen.dart';
import '../widgets/marketplace_access_guard.dart';
import '../widgets/marketplace_service_card.dart';
import 'service_detail_screen.dart';

/// Public SME vendor storefront profile displaying bio, operating coverage,
/// portfolio highlights, and sample approved service listings.
class VendorPublicProfileScreen extends StatelessWidget {
  const VendorPublicProfileScreen({
    super.key,
    required this.vendor,
    this.catalogRepository,
    this.discoveryRepository,
    this.sessionOverride,
    this.isAuthenticatedOverride,
    this.isAdminOverride,
  });

  final VendorPublicProfile vendor;
  final MarketplaceCatalogRepository? catalogRepository;
  final PreviewDiscoveryStore? discoveryRepository;
  final AppSession? sessionOverride;
  final bool? isAuthenticatedOverride;
  final bool? isAdminOverride;

  @override
  Widget build(BuildContext context) {
    final catalog =
        catalogRepository ?? PreviewMarketplaceCatalogRepository.instance;
    final discovery = discoveryRepository ?? PreviewDiscoveryStore.instance;
    final services = catalog.getServicesForVendor(vendor.id);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Vendor Profile'),
        actions: const [AppDrawerMenuButton()],
      ),
      endDrawer: buildRoleNavigationDrawer(context, activeItemId: 'dashboard'),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 720),
              child: ListenableBuilder(
                listenable: discovery,
                builder: (context, _) {
                  final shortlisted = discovery.isVendorShortlisted(vendor.id);

                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (vendor.isSamplePreview) ...[
                        const AppPreviewBanner(
                          title: 'Sample Vendor Profile Preview',
                          message:
                              'Confidential tax, permit, and payout credentials are never exposed on public vendor profiles.',
                        ),
                        const SizedBox(height: 14),
                      ],
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(20),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Container(
                                    padding: const EdgeInsets.all(12),
                                    decoration: BoxDecoration(
                                      color: AppColors.primaryLight,
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                    child: const Icon(
                                      Icons.storefront_outlined,
                                      size: 26,
                                      color: AppColors.primary,
                                    ),
                                  ),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          vendor.businessName,
                                          style: const TextStyle(
                                            fontSize: 18.5,
                                            fontWeight: FontWeight.w800,
                                            color: AppColors.textPrimary,
                                          ),
                                        ),
                                        const SizedBox(height: 2),
                                        Text(
                                          '${vendor.businessEntityType} • ${vendor.yearsInOperation} yrs in operation',
                                          style: const TextStyle(
                                            fontSize: 12.5,
                                            color: AppColors.textMuted,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                  Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      const Icon(
                                        Icons.star_rounded,
                                        size: 18,
                                        color: AppColors.warning,
                                      ),
                                      const SizedBox(width: 3),
                                      Text(
                                        '${vendor.averageRating.toStringAsFixed(1)} (${vendor.totalReviews})',
                                        style: const TextStyle(
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                              const SizedBox(height: 14),
                              Text(
                                vendor.bio,
                                style: const TextStyle(
                                  fontSize: 13.5,
                                  height: 1.5,
                                  color: AppColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: 12),
                              Text(
                                'Operating Base: ${vendor.operatingAddress}',
                                style: const TextStyle(fontSize: 13),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                'Coverage Area: ${vendor.serviceCoverage}',
                                style: const TextStyle(fontSize: 13),
                              ),
                              const SizedBox(height: 14),
                              SizedBox(
                                width: double.infinity,
                                child: OutlinedButton.icon(
                                  onPressed: () {
                                    if (!MarketplaceAccessGuard
                                        .ensureCanShortlist(
                                          context,
                                          sessionOverride: sessionOverride,
                                          isAuthenticatedOverride:
                                              isAuthenticatedOverride,
                                          isAdminOverride: isAdminOverride,
                                        )) {
                                      return;
                                    }
                                    discovery.toggleShortlistVendor(vendor.id);
                                  },
                                  icon: Icon(
                                    shortlisted
                                        ? Icons.bookmark_rounded
                                        : Icons.bookmark_border_rounded,
                                  ),
                                  label: Text(
                                    shortlisted
                                        ? 'Vendor Shortlisted'
                                        : 'Shortlist Vendor',
                                  ),
                                ),
                              ),
                              const SizedBox(height: 8),
                              SizedBox(
                                width: double.infinity,
                                child: TextButton.icon(
                                  onPressed: () {
                                    Navigator.of(context).push(
                                      MaterialPageRoute<void>(
                                        builder: (_) => VendorReviewsScreen(
                                          vendorId: vendor.id,
                                          vendorName: vendor.businessName,
                                        ),
                                      ),
                                    );
                                  },
                                  icon: const Icon(Icons.star_outline),
                                  label: const Text('View Reviews & Ratings'),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 18),
                      const AppSectionHeader(title: 'Portfolio Highlights'),
                      const SizedBox(height: 8),
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            children: vendor.portfolioHighlights
                                .map(
                                  (highlight) => Padding(
                                    padding: const EdgeInsets.only(bottom: 8),
                                    child: Row(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        const Icon(
                                          Icons.collections_bookmark_outlined,
                                          size: 18,
                                          color: AppColors.primary,
                                        ),
                                        const SizedBox(width: 8),
                                        Expanded(
                                          child: Text(
                                            highlight,
                                            style: const TextStyle(
                                              fontSize: 13.5,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                )
                                .toList(),
                          ),
                        ),
                      ),
                      const SizedBox(height: 18),
                      AppSectionHeader(
                        title: 'Sample Service Offerings (${services.length})',
                      ),
                      const SizedBox(height: 10),
                      for (var i = 0; i < services.length; i++) ...[
                        MarketplaceServiceCard(
                          service: services[i],
                          isShortlisted: discovery.isServiceShortlisted(
                            services[i].id,
                          ),
                          onTap: () {
                            Navigator.of(context).push(
                              MaterialPageRoute(
                                builder: (_) => ServiceDetailScreen(
                                  service: services[i],
                                  catalogRepository: catalog,
                                  discoveryRepository: discovery,
                                  sessionOverride: sessionOverride,
                                  isAuthenticatedOverride:
                                      isAuthenticatedOverride,
                                  isAdminOverride: isAdminOverride,
                                ),
                              ),
                            );
                          },
                          onToggleShortlist: () {
                            if (!MarketplaceAccessGuard.ensureCanShortlist(
                              context,
                              sessionOverride: sessionOverride,
                              isAuthenticatedOverride: isAuthenticatedOverride,
                              isAdminOverride: isAdminOverride,
                            )) {
                              return;
                            }
                            discovery.toggleShortlistService(services[i].id);
                          },
                        ),
                        if (i < services.length - 1) const SizedBox(height: 12),
                      ],
                    ],
                  );
                },
              ),
            ),
          ),
        ),
      ),
    );
  }
}
