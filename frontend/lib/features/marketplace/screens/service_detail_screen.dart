import 'package:flutter/material.dart';

import '../../../core/preview/marketplace_catalog_repository.dart';
import '../../../core/preview/preview_marketplace_repository.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../bookings_payments/screens/custom_inquiry_sheet.dart';
import '../../bookings_payments/screens/direct_booking_sheet.dart';
import '../models/marketplace_models.dart';
import '../widgets/marketplace_access_guard.dart';
import 'vendor_public_profile_screen.dart';

/// Full service details view displaying pricing structure, packages,
/// coverage area, available schedule slots, vendor storefront link, and
/// role-gated transactional actions.
class ServiceDetailScreen extends StatefulWidget {
  const ServiceDetailScreen({
    super.key,
    required this.service,
    this.catalogRepository,
    this.discoveryRepository,
    this.sessionOverride,
    this.isAuthenticatedOverride,
    this.isVerifiedOverride,
    this.isAdminOverride,
  });

  final MarketplaceService service;
  final MarketplaceCatalogRepository? catalogRepository;
  final PreviewDiscoveryStore? discoveryRepository;
  final AppSession? sessionOverride;
  final bool? isAuthenticatedOverride;
  final bool? isVerifiedOverride;
  final bool? isAdminOverride;

  @override
  State<ServiceDetailScreen> createState() => _ServiceDetailScreenState();
}

class _ServiceDetailScreenState extends State<ServiceDetailScreen> {
  late final MarketplaceCatalogRepository _catalog =
      widget.catalogRepository ?? PreviewMarketplaceCatalogRepository.instance;
  late final PreviewDiscoveryStore _discovery =
      widget.discoveryRepository ?? PreviewDiscoveryStore.instance;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        _discovery.recordServiceExplored(widget.service.id);
      }
    });
  }

  void _toggleShortlist() {
    if (!MarketplaceAccessGuard.ensureCanShortlist(
      context,
      sessionOverride: widget.sessionOverride,
      isAuthenticatedOverride: widget.isAuthenticatedOverride,
      isAdminOverride: widget.isAdminOverride,
    )) {
      return;
    }
    _discovery.toggleShortlistService(widget.service.id);
    final added = _discovery.isServiceShortlisted(widget.service.id);
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          added
              ? '${widget.service.name} added to your Event Plan shortlist.'
              : '${widget.service.name} removed from shortlist.',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final service = widget.service;
    final vendor = _catalog.getVendorById(service.vendorId);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Service Details'),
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
                listenable: _discovery,
                builder: (context, _) {
                  final shortlisted = _discovery.isServiceShortlisted(
                    service.id,
                  );

                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (service.isSamplePreview) ...[
                        const AppPreviewBanner(
                          title: 'Sample Service Preview',
                          message:
                              'Pricing, schedule dates, and vendor details shown here are sample presentation data.',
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
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Expanded(
                                    child: Wrap(
                                      spacing: 8,
                                      runSpacing: 6,
                                      crossAxisAlignment:
                                          WrapCrossAlignment.center,
                                      children: [
                                        Container(
                                          padding: const EdgeInsets.symmetric(
                                            horizontal: 10,
                                            vertical: 4,
                                          ),
                                          decoration: BoxDecoration(
                                            color: AppColors.primaryLight,
                                            borderRadius: BorderRadius.circular(
                                              8,
                                            ),
                                          ),
                                          child: Text(
                                            service.categoryName,
                                            style: const TextStyle(
                                              fontSize: 12,
                                              fontWeight: FontWeight.w700,
                                              color: AppColors.primary,
                                            ),
                                          ),
                                        ),
                                        Text(
                                          service.specialty,
                                          style: const TextStyle(
                                            fontSize: 12.5,
                                            color: AppColors.textMuted,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                  const SizedBox(width: 8),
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
                                        '${service.averageRating.toStringAsFixed(1)} (${service.reviewCount})',
                                        style: const TextStyle(
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                              const SizedBox(height: 12),
                              Text(
                                service.name,
                                style: const TextStyle(
                                  fontSize: 22,
                                  fontWeight: FontWeight.w800,
                                  color: AppColors.textPrimary,
                                ),
                              ),
                              const SizedBox(height: 8),
                              Text(
                                service.description,
                                style: const TextStyle(
                                  fontSize: 14,
                                  height: 1.5,
                                  color: AppColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: 16),
                              const Divider(),
                              const SizedBox(height: 14),
                              Row(
                                children: [
                                  Expanded(
                                    child: _MetricTile(
                                      label: 'Starting Rate (${service.pricingMethod.label})',
                                      value:
                                          '${formatPhp(service.startingPricePhp)} / ${service.displayUnit}',
                                    ),
                                  ),
                                  Expanded(
                                    child: _MetricTile(
                                      label: 'Service Coverage',
                                      value: service.serviceCoverage,
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 10),
                              _MetricTile(
                                label: 'Primary Base Location',
                                value:
                                    '${service.city}, ${service.province} (${service.region})',
                              ),
                              if (service.minUnits != null) ...[
                                const SizedBox(height: 10),
                                _MetricTile(
                                  label: 'Capacity / Order Minimum',
                                  value:
                                      '${service.minUnits}–${service.maxUnits ?? service.minUnits} ${service.displayUnit}',
                                ),
                              ],
                              if (service.additionalRequirements != null) ...[
                                const SizedBox(height: 10),
                                _MetricTile(
                                  label: 'Booking Conditions',
                                  value: service.additionalRequirements!,
                                ),
                              ],
                            ],
                          ),
                        ),
                      ),
                      if (vendor != null) ...[
                        const SizedBox(height: 14),
                        Card(
                          child: ListTile(
                            contentPadding: const EdgeInsets.all(16),
                            leading: Container(
                              padding: const EdgeInsets.all(10),
                              decoration: BoxDecoration(
                                color: AppColors.primaryLight,
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: const Icon(
                                Icons.storefront_outlined,
                                color: AppColors.primary,
                              ),
                            ),
                            title: Text(
                              vendor.businessName,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                                fontSize: 15,
                              ),
                            ),
                            subtitle: Text(
                              '${vendor.serviceCoverage} • ${vendor.yearsInOperation} yrs in operation',
                              style: const TextStyle(fontSize: 12.5),
                            ),
                            trailing: const Icon(Icons.chevron_right_rounded),
                            onTap: () {
                              Navigator.of(context).push(
                                MaterialPageRoute(
                                  builder: (_) => VendorPublicProfileScreen(
                                    vendor: vendor,
                                    catalogRepository: _catalog,
                                    discoveryRepository: _discovery,
                                    sessionOverride: widget.sessionOverride,
                                    isAuthenticatedOverride:
                                        widget.isAuthenticatedOverride,
                                    isAdminOverride: widget.isAdminOverride,
                                  ),
                                ),
                              );
                            },
                          ),
                        ),
                      ],
                      if (service.showcaseHighlights.isNotEmpty) ...[
                        const SizedBox(height: 18),
                        const AppSectionHeader(title: 'Portfolio Highlights'),
                        const SizedBox(height: 8),
                        Card(
                          child: Padding(
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              children: service.showcaseHighlights
                                  .map(
                                    (item) => Padding(
                                      padding: const EdgeInsets.only(bottom: 8),
                                      child: Row(
                                        crossAxisAlignment:
                                            CrossAxisAlignment.start,
                                        children: [
                                          const Icon(
                                            Icons.check_circle_outline_rounded,
                                            size: 18,
                                            color: AppColors.primary,
                                          ),
                                          const SizedBox(width: 8),
                                          Expanded(
                                            child: Text(
                                              item,
                                              style: const TextStyle(
                                                fontSize: 13.5,
                                                color: AppColors.textPrimary,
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
                      ],
                      if (service.packages.isNotEmpty) ...[
                        const SizedBox(height: 18),
                        const AppSectionHeader(title: 'Packages & Pricing'),
                        const SizedBox(height: 8),
                        for (final pkg in service.packages)
                          Card(
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      Expanded(
                                        child: Text(
                                          pkg.packageName,
                                          style: const TextStyle(
                                            fontSize: 15,
                                            fontWeight: FontWeight.w700,
                                          ),
                                        ),
                                      ),
                                      Text(
                                        formatPhp(pkg.pricePhp),
                                        style: const TextStyle(
                                          fontSize: 15,
                                          fontWeight: FontWeight.w800,
                                          color: AppColors.primary,
                                        ),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 6),
                                  Text(
                                    pkg.description,
                                    style: const TextStyle(
                                      fontSize: 13,
                                      color: AppColors.textSecondary,
                                    ),
                                  ),
                                  const SizedBox(height: 8),
                                  for (final inc in pkg.includedItems)
                                    Padding(
                                      padding: const EdgeInsets.only(bottom: 3),
                                      child: Text(
                                        '• $inc',
                                        style: const TextStyle(fontSize: 12.5),
                                      ),
                                    ),
                                ],
                              ),
                            ),
                          ),
                      ],
                      if (service.availableDates.isNotEmpty) ...[
                        const SizedBox(height: 18),
                        const AppSectionHeader(
                          title: 'Sample Open Dates',
                          subtitle: 'Schedule booking opens in Milestone 3',
                        ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: service.availableDates
                              .map(
                                (d) => Chip(
                                  avatar: const Icon(
                                    Icons.calendar_today_outlined,
                                    size: 14,
                                  ),
                                  label: Text(d),
                                  side: const BorderSide(
                                    color: AppColors.border,
                                  ),
                                  backgroundColor: AppColors.surface,
                                ),
                              )
                              .toList(),
                        ),
                      ],
                      const SizedBox(height: 22),
                      SizedBox(
                        width: double.infinity,
                        child: OutlinedButton.icon(
                          onPressed: _toggleShortlist,
                          icon: Icon(
                            shortlisted
                                ? Icons.bookmark_rounded
                                : Icons.bookmark_border_rounded,
                          ),
                          label: Text(
                            shortlisted
                                ? 'Shortlisted in Event Plan'
                                : 'Save to Event Plan Shortlist',
                          ),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Expanded(
                            child: OutlinedButton(
                              onPressed: () =>
                                  MarketplaceAccessGuard.handleTransactionalAction(
                                    context,
                                    actionName: 'Submit Custom Inquiry',
                                    serviceName: service.name,
                                    onAuthorized: service.isSamplePreview
                                        ? null
                                        : () => showCustomInquirySheet(
                                            context,
                                            service: service,
                                          ),
                                    sessionOverride: widget.sessionOverride,
                                    isAuthenticatedOverride:
                                        widget.isAuthenticatedOverride,
                                    isVerifiedOverride:
                                        widget.isVerifiedOverride,
                                    isAdminOverride: widget.isAdminOverride,
                                  ),
                              child: const Text('Custom Inquiry'),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: ElevatedButton(
                              style: ElevatedButton.styleFrom(
                                minimumSize: const Size(0, 48),
                              ),
                              onPressed:
                                  service.pricingMethod ==
                                      MarketplacePricingMethod.customQuotation
                                  ? null
                                  : () =>
                                        MarketplaceAccessGuard.handleTransactionalAction(
                                          context,
                                          actionName: 'Request Direct Booking',
                                          serviceName: service.name,
                                          onAuthorized: service.isSamplePreview
                                              ? null
                                              : () => showDirectBookingSheet(
                                                  context,
                                                  service: service,
                                                ),
                                          sessionOverride:
                                              widget.sessionOverride,
                                          isAuthenticatedOverride:
                                              widget.isAuthenticatedOverride,
                                          isVerifiedOverride:
                                              widget.isVerifiedOverride,
                                          isAdminOverride:
                                              widget.isAdminOverride,
                                        ),
                              child: Text(
                                service.pricingMethod ==
                                        MarketplacePricingMethod.customQuotation
                                    ? 'Quote Only'
                                    : 'Direct Book',
                              ),
                            ),
                          ),
                        ],
                      ),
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

class _MetricTile extends StatelessWidget {
  const _MetricTile({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(right: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: const TextStyle(fontSize: 11.5, color: AppColors.textMuted),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: const TextStyle(
              fontSize: 13.5,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
        ],
      ),
    );
  }
}
