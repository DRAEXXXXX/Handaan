import 'package:flutter/material.dart';

import '../../../core/preview/marketplace_catalog_repository.dart';
import '../../../core/preview/preview_marketplace_repository.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../models/marketplace_models.dart';
import 'service_detail_screen.dart';
import 'vendor_public_profile_screen.dart';

/// Standalone route wrapper around [EventPlanPreviewView] for drawer navigation.
class EventPlanPreviewScreen extends StatelessWidget {
  const EventPlanPreviewScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Event Plan Preview'),
        actions: const [AppDrawerMenuButton()],
      ),
      endDrawer: buildRoleNavigationDrawer(context, activeItemId: 'event_plan'),
      body: const GlassBackdrop(
        child: SafeArea(child: EventPlanPreviewView()),
      ),
    );
  }
}

/// Lightweight Event Coordinator planning preview allowing signed-in users to
/// organize shortlisted services and vendors into a basic event plan draft.
///
/// Explicitly limited to shortlist organization and subtotal estimation; full
/// project management, task assignment, and collaboration remain out of scope.
class EventPlanPreviewView extends StatefulWidget {
  const EventPlanPreviewView({
    super.key,
    this.catalogRepository,
    this.discoveryRepository,
    this.sessionOverride,
    this.onBrowseServices,
    this.bottomPadding = 24,
  });

  final MarketplaceCatalogRepository? catalogRepository;
  final PreviewDiscoveryStore? discoveryRepository;
  final AppSession? sessionOverride;
  final VoidCallback? onBrowseServices;
  final double bottomPadding;

  @override
  State<EventPlanPreviewView> createState() => _EventPlanPreviewViewState();
}

class _EventPlanPreviewViewState extends State<EventPlanPreviewView> {
  late final MarketplaceCatalogRepository _catalog =
      widget.catalogRepository ?? PreviewMarketplaceCatalogRepository.instance;
  late final PreviewDiscoveryStore _discovery =
      widget.discoveryRepository ?? PreviewDiscoveryStore.instance;

  late final TextEditingController _titleController;
  late final TextEditingController _locationController;

  @override
  void initState() {
    super.initState();
    _titleController = TextEditingController(text: _discovery.eventPlan.title);
    _locationController = TextEditingController(
      text: _discovery.eventPlan.location,
    );
  }

  @override
  void dispose() {
    _titleController.dispose();
    _locationController.dispose();
    super.dispose();
  }

  Future<void> _pickDate() async {
    final current = _discovery.eventPlan.targetDate;
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: current ?? now.add(const Duration(days: 30)),
      firstDate: now,
      lastDate: DateTime(now.year + 3),
    );
    if (picked != null) {
      _discovery.updateEventPlan(targetDate: picked);
    }
  }

  String _formatDate(DateTime dt) {
    final m = dt.month.toString().padLeft(2, '0');
    final d = dt.day.toString().padLeft(2, '0');
    return '${dt.year}-$m-$d';
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: _discovery,
      builder: (context, _) {
        final plan = _discovery.eventPlan;
        final services = _discovery.shortlistedServiceIds
            .map(_catalog.getServiceById)
            .whereType<MarketplaceService>()
            .toList();
        final vendors = _discovery.shortlistedVendorIds
            .map(_catalog.getVendorById)
            .whereType<VendorPublicProfile>()
            .toList();
        final subtotal = _discovery.computeShortlistSubtotal(_catalog);

        return SingleChildScrollView(
          padding: EdgeInsets.fromLTRB(16, 16, 16, widget.bottomPadding),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 820),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const AppPreviewBanner(
                    title: 'Event Plan Preview (Shortlist Organizer)',
                    message:
                        'Lightweight preview for organizing shortlisted services and vendors. Formal inquiries, bookings, and full event project management are reserved for future releases.',
                  ),
                  const SizedBox(height: 16),
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Basic Event Plan Details',
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.w700,
                              color: AppColors.textPrimary,
                            ),
                          ),
                          const SizedBox(height: 12),
                          TextField(
                            controller: _titleController,
                            decoration: const InputDecoration(
                              labelText: 'Event Title',
                              hintText: 'e.g. Marco\'s 30th Birthday in Davao',
                            ),
                            onChanged: (v) =>
                                _discovery.updateEventPlan(title: v),
                          ),
                          const SizedBox(height: 12),
                          TextField(
                            controller: _locationController,
                            decoration: const InputDecoration(
                              labelText: 'Event Location',
                              hintText: 'City, Municipality, or Venue Area',
                              prefixIcon: Icon(Icons.location_on_outlined),
                            ),
                            onChanged: (v) =>
                                _discovery.updateEventPlan(location: v),
                          ),
                          const SizedBox(height: 12),
                          Row(
                            children: [
                              Expanded(
                                child: OutlinedButton.icon(
                                  onPressed: _pickDate,
                                  icon: const Icon(
                                    Icons.calendar_today_outlined,
                                    size: 18,
                                  ),
                                  label: Text(
                                    plan.targetDate != null
                                        ? 'Target Date: ${_formatDate(plan.targetDate!)}'
                                        : 'Select Target Date',
                                  ),
                                ),
                              ),
                              if (plan.targetDate != null) ...[
                                const SizedBox(width: 8),
                                IconButton(
                                  tooltip: 'Clear date',
                                  onPressed: () =>
                                      _discovery.updateEventPlan(clearDate: true),
                                  icon: const Icon(Icons.clear_rounded),
                                ),
                              ],
                            ],
                          ),
                          const SizedBox(height: 14),
                          const Divider(),
                          const SizedBox(height: 12),
                          Row(
                            children: [
                              const Expanded(
                                child: Text(
                                  'Estimated Starting Subtotal',
                                  style: TextStyle(
                                    fontSize: 14,
                                    fontWeight: FontWeight.w600,
                                    color: AppColors.textSecondary,
                                  ),
                                ),
                              ),
                              Text(
                                formatPhp(subtotal),
                                style: const TextStyle(
                                  fontSize: 20,
                                  fontWeight: FontWeight.w800,
                                  color: AppColors.primary,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 4),
                          const Text(
                            'Sum of starting base rates of shortlisted services (subject to vendor quotation & guest count).',
                            style: TextStyle(
                              fontSize: 11.5,
                              color: AppColors.textMuted,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 18),
                  AppSectionHeader(
                    title: 'Shortlisted Services (${services.length})',
                  ),
                  const SizedBox(height: 10),
                  if (services.isEmpty)
                    AppEmptyState(
                      icon: Icons.bookmark_border_rounded,
                      title: 'No Shortlisted Services Yet',
                      subtitle:
                          'Bookmark services from Explore to build your event plan.',
                      action: widget.onBrowseServices != null
                          ? OutlinedButton(
                              onPressed: widget.onBrowseServices,
                              child: const Text('Explore Services'),
                            )
                          : null,
                    )
                  else
                    for (final srv in services)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: Card(
                          child: ListTile(
                            leading: ClipRRect(
                              borderRadius: BorderRadius.circular(10),
                              child: SizedBox(
                                width: 52,
                                height: 52,
                                child: srv.imageUrl != null &&
                                        srv.imageUrl!.trim().isNotEmpty
                                    ? Image.network(
                                        srv.imageUrl!,
                                        fit: BoxFit.cover,
                                        errorBuilder: (_, _, _) => Container(
                                          color: AppColors.primaryLight,
                                          child: const Icon(
                                            Icons.celebration_outlined,
                                            color: AppColors.primary,
                                            size: 22,
                                          ),
                                        ),
                                      )
                                    : Container(
                                        color: AppColors.primaryLight,
                                        child: const Icon(
                                          Icons.celebration_outlined,
                                          color: AppColors.primary,
                                          size: 22,
                                        ),
                                      ),
                              ),
                            ),
                            title: Text(
                              srv.name,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            subtitle: Text(
                              '${srv.vendorName} • ${formatPhp(srv.startingPricePhp)} / ${srv.displayUnit}',
                            ),
                            trailing: IconButton(
                              tooltip: 'Remove from shortlist',
                              icon: const Icon(Icons.close_rounded),
                              onPressed: () =>
                                  _discovery.toggleShortlistService(srv.id),
                            ),
                            onTap: () {
                              Navigator.of(context).push(
                                MaterialPageRoute(
                                  builder: (_) => ServiceDetailScreen(
                                    service: srv,
                                    catalogRepository: _catalog,
                                    discoveryRepository: _discovery,
                                    sessionOverride: widget.sessionOverride,
                                  ),
                                ),
                              );
                            },
                          ),
                        ),
                      ),
                  const SizedBox(height: 18),
                  AppSectionHeader(
                    title: 'Shortlisted Vendors (${vendors.length})',
                  ),
                  const SizedBox(height: 10),
                  if (vendors.isEmpty)
                    const Card(
                      child: Padding(
                        padding: EdgeInsets.all(16),
                        child: Text(
                          'No vendors shortlisted yet. Open any vendor storefront profile to save it here.',
                          style: TextStyle(
                            fontSize: 13,
                            color: AppColors.textSecondary,
                          ),
                        ),
                      ),
                    )
                  else
                    for (final vendor in vendors)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 10),
                        child: Card(
                          child: ListTile(
                            leading: const Icon(
                              Icons.storefront_outlined,
                              color: AppColors.primary,
                            ),
                            title: Text(
                              vendor.businessName,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            subtitle: Text(vendor.serviceCoverage),
                            trailing: IconButton(
                              tooltip: 'Remove vendor',
                              icon: const Icon(Icons.close_rounded),
                              onPressed: () =>
                                  _discovery.toggleShortlistVendor(vendor.id),
                            ),
                            onTap: () {
                              Navigator.of(context).push(
                                MaterialPageRoute(
                                  builder: (_) => VendorPublicProfileScreen(
                                    vendor: vendor,
                                    catalogRepository: _catalog,
                                    discoveryRepository: _discovery,
                                    sessionOverride: widget.sessionOverride,
                                  ),
                                ),
                              );
                            },
                          ),
                        ),
                      ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}
