import 'package:flutter/material.dart';

import '../../../core/preview/marketplace_catalog_repository.dart';
import '../../../core/preview/preview_marketplace_repository.dart';
import '../../../core/services/handaan_api_client.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../../bookings_payments/services/milestone3_api_service.dart';
import '../../profile/screens/profile_screen.dart';
import '../models/ai_discovery_models.dart';
import '../models/marketplace_models.dart';
import '../services/ai_discovery_repository.dart';
import '../widgets/marketplace_access_guard.dart';
import '../widgets/marketplace_service_card.dart';
import 'service_detail_screen.dart';
import 'vendor_public_profile_screen.dart';

/// Mobile-first marketplace exploration view supporting categories, search,
/// filtering, featured listings, and personalized discovery rails backed by
/// real user exploration interactions.
class MarketplaceExploreView extends StatefulWidget {
  const MarketplaceExploreView({
    super.key,
    this.catalogRepository,
    this.discoveryRepository,
    this.discoveryApiRepository,
    this.sessionOverride,
    this.bottomPadding = 24,
    this.onOpenAiDiscovery,
    this.onShowGuestSheet,
  });

  final MarketplaceCatalogRepository? catalogRepository;
  final PreviewDiscoveryStore? discoveryRepository;
  final AiDiscoveryRepository? discoveryApiRepository;
  final AppSession? sessionOverride;
  final double bottomPadding;
  final VoidCallback? onOpenAiDiscovery;
  final VoidCallback? onShowGuestSheet;

  @override
  State<MarketplaceExploreView> createState() => _MarketplaceExploreViewState();
}

class _MarketplaceExploreViewState extends State<MarketplaceExploreView> {
  late MarketplaceCatalogRepository _catalog =
      widget.catalogRepository ?? PreviewMarketplaceCatalogRepository.instance;
  late final PreviewDiscoveryStore _discovery =
      widget.discoveryRepository ?? PreviewDiscoveryStore.instance;
  late final AiDiscoveryRepository _aiRepository =
      widget.discoveryApiRepository ??
      LiveAiDiscoveryRepository(session: widget.sessionOverride);
  final _searchController = TextEditingController();
  final _searchFocusNode = FocusNode();

  MarketplaceSearchFilter _filter = const MarketplaceSearchFilter();
  bool _isLiveCatalog = false;
  bool _searchExpanded = false;
  bool _aiLoading = false;
  String? _aiValidationError;
  String? _aiError;
  AiDiscoverResponseModel? _aiResponse;
  VoidCallback? _lastAiAction;

  @override
  void initState() {
    super.initState();
    if (widget.catalogRepository == null) {
      _loadLiveCatalog();
    }
  }

  Future<void> _loadLiveCatalog() async {
    try {
      final results = await Future.wait([
        Milestone3ApiService.instance.fetchCategories(),
        Milestone3ApiService.instance.fetchPublicServices(),
      ]);
      final categories = results[0] as List<MarketplaceCategory>;
      final services = results[1] as List<MarketplaceService>;
      if (!mounted || services.isEmpty) return;
      setState(() {
        _catalog = LiveMarketplaceCatalogRepository(
          categories: categories,
          services: services,
        );
        _isLiveCatalog = true;
      });
    } catch (_) {
      // Keep preview fallback silently when backend is unreachable or offline.
    }
  }

  @override
  void dispose() {
    _searchController.dispose();
    _searchFocusNode.dispose();
    super.dispose();
  }

  Future<void> _submitAiDiscovery([String? preset]) async {
    if (preset != null) {
      _searchController.text = preset;
      setState(() {
        _searchExpanded = true;
        _filter = _filter.copyWith(query: '');
      });
    }
    final prompt = _searchController.text.trim();
    if (prompt.length < 5) {
      setState(() {
        _searchExpanded = true;
        _aiValidationError = 'Enter at least 5 characters to run AI discovery.';
        _aiError = null;
      });
      return;
    }

    setState(() {
      _searchExpanded = true;
      _aiLoading = true;
      _aiValidationError = null;
      _aiError = null;
      _lastAiAction = () => _submitAiDiscovery();
    });

    try {
      final response = await _aiRepository.discover(prompt);
      if (!mounted) return;
      setState(() {
        _aiResponse = response;
        _aiLoading = false;
      });
    } on HandaanApiException catch (err) {
      if (!mounted) return;
      setState(() {
        _aiLoading = false;
        _aiError = err.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _aiLoading = false;
        _aiError = 'AI discovery is temporarily unavailable.';
      });
    }
  }

  Future<void> _openAiRefineDialog() async {
    final currentBrief = _aiResponse?.brief;
    if (currentBrief == null) return;

    final eventTypeCtrl = TextEditingController(
      text: currentBrief.eventType ?? '',
    );
    final locationCtrl = TextEditingController(
      text: currentBrief.location ?? '',
    );
    final budgetCtrl = TextEditingController(
      text: currentBrief.budgetMaxPhp != null
          ? currentBrief.budgetMaxPhp!.toStringAsFixed(0)
          : '',
    );
    final guestCtrl = TextEditingController(
      text: currentBrief.guestCount?.toString() ?? '',
    );
    DateTime? selectedDate = currentBrief.eventDate;

    final refinedRequest = await showDialog<AiCriteriaRefinePayload>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Refine Event Search'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                TextField(
                  controller: eventTypeCtrl,
                  decoration: const InputDecoration(labelText: 'Event Type'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: locationCtrl,
                  decoration: const InputDecoration(labelText: 'City / Location'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: budgetCtrl,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(labelText: 'Max Budget (PHP)'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: guestCtrl,
                  keyboardType: TextInputType.number,
                  decoration: const InputDecoration(labelText: 'Guest Count'),
                ),
                const SizedBox(height: 10),
                OutlinedButton.icon(
                  onPressed: () async {
                    final now = DateTime.now();
                    final picked = await showDatePicker(
                      context: context,
                      initialDate:
                          selectedDate ?? now.add(const Duration(days: 30)),
                      firstDate: now,
                      lastDate: DateTime(now.year + 3),
                    );
                    if (picked != null) {
                      setDialogState(() => selectedDate = picked);
                    }
                  },
                  icon: const Icon(Icons.calendar_today_outlined, size: 16),
                  label: Text(
                    selectedDate != null
                        ? formatIsoDate(selectedDate!)
                        : 'Select Event Date',
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: () {
                Navigator.of(dialogContext).pop(
                  AiCriteriaRefinePayload(
                    previousBrief: currentBrief,
                    eventType: eventTypeCtrl.text.trim().isEmpty
                        ? null
                        : eventTypeCtrl.text.trim(),
                    location: locationCtrl.text.trim().isEmpty
                        ? null
                        : locationCtrl.text.trim(),
                    requiredCategories: currentBrief.requiredCategories,
                    budgetMaxPhp: double.tryParse(budgetCtrl.text.trim()),
                    guestCount: int.tryParse(guestCtrl.text.trim()),
                    eventDate: selectedDate,
                  ),
                );
              },
              child: const Text('Apply'),
            ),
          ],
        ),
      ),
    );

    eventTypeCtrl.dispose();
    locationCtrl.dispose();
    budgetCtrl.dispose();
    guestCtrl.dispose();

    if (refinedRequest == null || !mounted) return;
    setState(() {
      _aiLoading = true;
      _aiError = null;
      _lastAiAction = () => _submitAiDiscovery();
    });
    try {
      final response = await _aiRepository.refine(refinedRequest);
      if (!mounted) return;
      setState(() {
        _aiResponse = response;
        _aiLoading = false;
      });
    } on HandaanApiException catch (err) {
      if (!mounted) return;
      setState(() {
        _aiLoading = false;
        _aiError = err.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _aiLoading = false;
        _aiError = 'Unable to refine results right now.';
      });
    }
  }

  void _openService(MarketplaceService service) {
    _discovery.recordServiceExplored(service.id);
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => ServiceDetailScreen(
          service: service,
          catalogRepository: _catalog,
          discoveryRepository: _discovery,
        ),
      ),
    );
  }

  void _openVendor(VendorPublicProfile vendor) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => VendorPublicProfileScreen(
          vendor: vendor,
          catalogRepository: _catalog,
          discoveryRepository: _discovery,
        ),
      ),
    );
  }

  void _toggleShortlist(MarketplaceService service) {
    if (!MarketplaceAccessGuard.ensureCanShortlist(
      context,
      sessionOverride: widget.sessionOverride,
    )) {
      return;
    }
    _discovery.toggleShortlistService(service.id);
    final added = _discovery.isServiceShortlisted(service.id);
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          added
              ? '${service.name} added to your Event Plan shortlist.'
              : '${service.name} removed from shortlist.',
        ),
      ),
    );
  }

  Future<void> _openFilterSheet() async {
    String? tempLocation = _filter.location;
    MarketplacePricingMethod? tempPricing = _filter.pricingMethod;
    double? tempMaxBudget = _filter.maxPricePhp;
    final locationController = TextEditingController(text: tempLocation ?? '');

    final applied = await showModalBottomSheet<MarketplaceSearchFilter>(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.surface,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (sheetContext) {
        return StatefulBuilder(
          builder: (context, setSheetState) {
            return Padding(
              padding: EdgeInsets.fromLTRB(
                20,
                20,
                20,
                MediaQuery.of(context).viewInsets.bottom + 20,
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Expanded(
                        child: Text(
                          'Filter Marketplace Services',
                          style: TextStyle(
                            fontSize: 17,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimary,
                          ),
                        ),
                      ),
                      TextButton(
                        onPressed: () => Navigator.of(sheetContext).pop(
                          MarketplaceSearchFilter(query: _filter.query),
                        ),
                        child: const Text('Reset All'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: locationController,
                    decoration: const InputDecoration(
                      labelText: 'Location / Coverage Area',
                      hintText: 'e.g. Davao, Tagaytay, Metro Manila',
                      prefixIcon: Icon(Icons.location_on_outlined),
                    ),
                    onChanged: (v) => tempLocation = v,
                  ),
                  const SizedBox(height: 16),
                  const Text(
                    'Pricing Structure',
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: AppColors.textPrimary,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: MarketplacePricingMethod.values.map((method) {
                      final selected = tempPricing == method;
                      return ChoiceChip(
                        label: Text(method.label),
                        selected: selected,
                        selectedColor: AppColors.primaryLight,
                        onSelected: (val) {
                          setSheetState(() {
                            tempPricing = val ? method : null;
                          });
                        },
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 16),
                  const Text(
                    'Max Base Rate',
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: AppColors.textPrimary,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    children: [
                      for (final cap in [10000.0, 35000.0, 50000.0, 100000.0])
                        ChoiceChip(
                          label: Text('Up to ${formatPhp(cap)}'),
                          selected: tempMaxBudget == cap,
                          selectedColor: AppColors.primaryLight,
                          onSelected: (val) {
                            setSheetState(() {
                              tempMaxBudget = val ? cap : null;
                            });
                          },
                        ),
                    ],
                  ),
                  const SizedBox(height: 20),
                  SizedBox(
                    width: double.infinity,
                    child: ElevatedButton(
                      onPressed: () {
                        Navigator.of(sheetContext).pop(
                          _filter.copyWith(
                            location: locationController.text.trim(),
                            clearLocation:
                                locationController.text.trim().isEmpty,
                            pricingMethod: tempPricing,
                            clearPricingMethod: tempPricing == null,
                            maxPricePhp: tempMaxBudget,
                            clearMaxPrice: tempMaxBudget == null,
                          ),
                        );
                      },
                      child: const Text('Apply Filters'),
                    ),
                  ),
                ],
              ),
            );
          },
        );
      },
    );

    locationController.dispose();
    if (applied != null && mounted) {
      setState(() => _filter = applied);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = widget.sessionOverride ?? AppSession.instance;
    final user = session.currentUser;
    final admin = session.currentAdmin;
    final categories = _catalog.getCategories();

    return ListenableBuilder(
      listenable: _discovery,
      builder: (context, _) {
        final recentlyExplored = _discovery.getRecentlyExplored(_catalog);
        final filteredServices = _filter.hasActiveFilters
            ? _catalog.searchServices(_filter)
            : <MarketplaceService>[];
        final featured = _catalog.getFeaturedServices();
        final popular = _catalog.getPopularServices();
        final anchorSlug = recentlyExplored.isNotEmpty
            ? recentlyExplored.first.categorySlug
            : _filter.categorySlug;
        final relatedCategories = _catalog.getRelatedCategories(anchorSlug);
        final suggestedVendors = _catalog.getSuggestedVendors(
          categorySlug: anchorSlug,
          location: _filter.location,
        );

        return SingleChildScrollView(
          padding: EdgeInsets.fromLTRB(16, 16, 16, widget.bottomPadding),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 920),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (!_isLiveCatalog) ...[
                    const AppPreviewBanner(
                      title: 'Sample Marketplace Preview',
                      message: 'Showing sample listings.',
                    ),
                    const SizedBox(height: 12),
                  ],
                  _AccountGreetingHeader(
                    session: session,
                    displayName: user?.firstName.isNotEmpty == true
                        ? user!.firstName
                        : (admin?.firstName ?? 'Guest'),
                    onShowGuestSheet: widget.onShowGuestSheet,
                  ),
                  const SizedBox(height: 12),
                  _IntegratedAiSearchSection(
                    controller: _searchController,
                    focusNode: _searchFocusNode,
                    expanded: _searchExpanded,
                    hasActiveFilters: _filter.hasActiveFilters,
                    aiLoading: _aiLoading,
                    aiValidationError: _aiValidationError,
                    aiError: _aiError,
                    aiResponse: _aiResponse,
                    discovery: _discovery,
                    onTapSearch: () => setState(() => _searchExpanded = true),
                    onCollapse: () {
                      _searchFocusNode.unfocus();
                      setState(() {
                        _searchExpanded = false;
                        _aiValidationError = null;
                      });
                    },
                    onClear: () {
                      _searchController.clear();
                      setState(() {
                        _filter = _filter.copyWith(query: '');
                        _aiResponse = null;
                        _aiError = null;
                        _aiValidationError = null;
                      });
                    },
                    onChanged: (value) {
                      setState(() {
                        _searchExpanded = true;
                        _aiValidationError = null;
                        _filter = _filter.copyWith(query: value);
                      });
                    },
                    onSubmitAi: _submitAiDiscovery,
                    onOpenFilter: _openFilterSheet,
                    onOpenRefine: _openAiRefineDialog,
                    onRetry: _lastAiAction,
                    onOpenService: _openService,
                    onToggleShortlist: _toggleShortlist,
                  ),
                  const SizedBox(height: 16),
                  const AppSectionHeader(
                    title: 'Service Categories',
                    subtitle: 'Tap a category to filter listings',
                  ),
                  const SizedBox(height: 10),
                  SizedBox(
                    height: 44,
                    child: ListView.separated(
                      scrollDirection: Axis.horizontal,
                      itemCount: categories.length + 1,
                      separatorBuilder: (_, _) => const SizedBox(width: 8),
                      itemBuilder: (context, index) {
                        if (index == 0) {
                          return ChoiceChip(
                            label: const Text('All'),
                            selected: _filter.categorySlug == null,
                            selectedColor: AppColors.primaryLight,
                            onSelected: (_) {
                              setState(() {
                                _filter = _filter.copyWith(clearCategory: true);
                              });
                            },
                          );
                        }
                        final cat = categories[index - 1];
                        final selected = _filter.categorySlug == cat.slug;
                        return ChoiceChip(
                          avatar: Icon(cat.icon, size: 16),
                          label: Text(cat.name),
                          selected: selected,
                          selectedColor: AppColors.primaryLight,
                          onSelected: (_) {
                            setState(() {
                              _filter = selected
                                  ? _filter.copyWith(clearCategory: true)
                                  : _filter.copyWith(categorySlug: cat.slug);
                            });
                          },
                        );
                      },
                    ),
                  ),
                  if (_filter.hasActiveFilters) ...[
                    const SizedBox(height: 16),
                    AppSectionHeader(
                      title: 'Matching Services (${filteredServices.length})',
                      trailing: TextButton(
                        onPressed: () {
                          _searchController.clear();
                          setState(() {
                            _filter = const MarketplaceSearchFilter();
                          });
                        },
                        child: const Text('Clear Filters'),
                      ),
                    ),
                    const SizedBox(height: 10),
                    if (filteredServices.isEmpty)
                      AppEmptyState(
                        icon: Icons.search_off_rounded,
                        title: 'No Matching Services Found',
                        subtitle:
                            'Try clearing one or more filters or broadening your search query.',
                        action: OutlinedButton(
                          onPressed: () {
                            _searchController.clear();
                            setState(() {
                              _filter = const MarketplaceSearchFilter();
                            });
                          },
                          child: const Text('Reset Filters'),
                        ),
                      )
                    else
                      _ResponsiveServiceList(
                        services: filteredServices,
                        discovery: _discovery,
                        onTap: _openService,
                        onToggleShortlist: _toggleShortlist,
                      ),
                  ] else ...[
                    if (recentlyExplored.isNotEmpty) ...[
                      const SizedBox(height: 22),
                      const AppSectionHeader(
                        title: 'Recently Explored',
                        subtitle: 'Based on services you opened in this session',
                      ),
                      const SizedBox(height: 10),
                      SizedBox(
                        height: 320,
                        child: ListView.separated(
                          scrollDirection: Axis.horizontal,
                          itemCount: recentlyExplored.length,
                          separatorBuilder: (_, _) => const SizedBox(width: 12),
                          itemBuilder: (context, index) {
                            final srv = recentlyExplored[index];
                            return SizedBox(
                              width: 260,
                              child: MarketplaceServiceCard(
                                service: srv,
                                compact: true,
                                isShortlisted: _discovery.isServiceShortlisted(
                                  srv.id,
                                ),
                                onTap: () => _openService(srv),
                                onToggleShortlist: () => _toggleShortlist(srv),
                              ),
                            );
                          },
                        ),
                      ),
                    ],
                    const SizedBox(height: 22),
                    const AppSectionHeader(
                      title: 'Featured Services',
                      subtitle: 'Highlighted sample event offerings across regions',
                    ),
                    const SizedBox(height: 10),
                    _ResponsiveServiceList(
                      services: featured,
                      discovery: _discovery,
                      onTap: _openService,
                      onToggleShortlist: _toggleShortlist,
                    ),
                    const SizedBox(height: 22),
                    const AppSectionHeader(
                      title: 'Popular Services',
                      subtitle: 'Frequently shortlisted service tiers',
                    ),
                    const SizedBox(height: 10),
                    SizedBox(
                      height: 320,
                      child: ListView.separated(
                        scrollDirection: Axis.horizontal,
                        itemCount: popular.length,
                        separatorBuilder: (_, _) => const SizedBox(width: 12),
                        itemBuilder: (context, index) {
                          final srv = popular[index];
                          return SizedBox(
                            width: 260,
                            child: MarketplaceServiceCard(
                              service: srv,
                              compact: true,
                              isShortlisted: _discovery.isServiceShortlisted(
                                srv.id,
                              ),
                              onTap: () => _openService(srv),
                              onToggleShortlist: () => _toggleShortlist(srv),
                            ),
                          );
                        },
                      ),
                    ),
                    const SizedBox(height: 22),
                    const AppSectionHeader(
                      title: 'Related Categories',
                      subtitle: 'Complementary event service types',
                    ),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: relatedCategories
                          .map(
                            (cat) => ActionChip(
                              avatar: Icon(cat.icon, size: 16),
                              label: Text(cat.name),
                              onPressed: () {
                                setState(() {
                                  _filter = _filter.copyWith(
                                    categorySlug: cat.slug,
                                  );
                                });
                              },
                            ),
                          )
                          .toList(),
                    ),
                    const SizedBox(height: 22),
                    const AppSectionHeader(
                      title: 'Suggested Vendors',
                      subtitle: 'SME partners offering services in this marketplace',
                    ),
                    const SizedBox(height: 10),
                    Column(
                      children: [
                        for (var i = 0; i < suggestedVendors.length; i++) ...[
                          VendorProfilePreviewCard(
                            vendor: suggestedVendors[i],
                            onTap: () => _openVendor(suggestedVendors[i]),
                          ),
                          if (i < suggestedVendors.length - 1)
                            const SizedBox(height: 10),
                        ],
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

class _AccountGreetingHeader extends StatelessWidget {
  const _AccountGreetingHeader({
    required this.session,
    required this.displayName,
    this.onShowGuestSheet,
  });

  final AppSession session;
  final String displayName;
  final VoidCallback? onShowGuestSheet;

  @override
  Widget build(BuildContext context) {
    final isAuth = session.isAuthenticated;
    final isAdmin = session.isAdmin;
    final isVerified = session.isVerifiedCustomer;

    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                isAuth ? 'Welcome, $displayName' : 'Explore Handaan',
                style: const TextStyle(
                  fontSize: 21,
                  fontWeight: FontWeight.w800,
                  color: AppColors.textPrimary,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                isAuth && !isAdmin
                    ? (isVerified
                          ? 'Verified Customer • Eligible for bookings & inquiries'
                          : 'Unverified Customer • Verify account in Profile before transacting')
                    : 'Discover vetted SME event services across the Philippines',
                style: const TextStyle(
                  fontSize: 12.5,
                  color: AppColors.textSecondary,
                ),
              ),
            ],
          ),
        ),
        if (isAuth && !isAdmin && !isVerified)
          TextButton(
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const ProfileScreen()),
              );
            },
            child: const Text('Verify'),
          )
        else if (!isAuth && onShowGuestSheet != null)
          TextButton(
            onPressed: onShowGuestSheet,
            child: const Text('Sign In'),
          ),
      ],
    );
  }
}

class _ResponsiveServiceList extends StatelessWidget {
  const _ResponsiveServiceList({
    required this.services,
    required this.discovery,
    required this.onTap,
    required this.onToggleShortlist,
  });

  final List<MarketplaceService> services;
  final PreviewDiscoveryStore discovery;
  final ValueChanged<MarketplaceService> onTap;
  final ValueChanged<MarketplaceService> onToggleShortlist;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth < 660) {
          return Column(
            children: [
              for (var i = 0; i < services.length; i++) ...[
                MarketplaceServiceCard(
                  service: services[i],
                  isShortlisted: discovery.isServiceShortlisted(services[i].id),
                  onTap: () => onTap(services[i]),
                  onToggleShortlist: () => onToggleShortlist(services[i]),
                ),
                if (i < services.length - 1) const SizedBox(height: 12),
              ],
            ],
          );
        }

        const spacing = 12.0;
        final cardWidth = (constraints.maxWidth - spacing) / 2;
        return Wrap(
          spacing: spacing,
          runSpacing: spacing,
          children: services
              .map(
                (srv) => SizedBox(
                  width: cardWidth,
                  child: MarketplaceServiceCard(
                    service: srv,
                    isShortlisted: discovery.isServiceShortlisted(srv.id),
                    onTap: () => onTap(srv),
                    onToggleShortlist: () => onToggleShortlist(srv),
                  ),
                ),
              )
              .toList(),
        );
      },
    );
  }
}

class _IntegratedAiSearchSection extends StatelessWidget {
  const _IntegratedAiSearchSection({
    required this.controller,
    required this.focusNode,
    required this.expanded,
    required this.hasActiveFilters,
    required this.aiLoading,
    required this.aiValidationError,
    required this.aiError,
    required this.aiResponse,
    required this.discovery,
    required this.onTapSearch,
    required this.onCollapse,
    required this.onClear,
    required this.onChanged,
    required this.onSubmitAi,
    required this.onOpenFilter,
    required this.onOpenRefine,
    required this.onRetry,
    required this.onOpenService,
    required this.onToggleShortlist,
  });

  static const _birthdayPreset =
      'Birthday party for 80 guests in Davao City with catering and photo under ₱35,000';
  static const _weddingPreset =
      'Garden wedding in Davao City for 150 guests with venue and catering around ₱180,000';

  final TextEditingController controller;
  final FocusNode focusNode;
  final bool expanded;
  final bool hasActiveFilters;
  final bool aiLoading;
  final String? aiValidationError;
  final String? aiError;
  final AiDiscoverResponseModel? aiResponse;
  final PreviewDiscoveryStore discovery;
  final VoidCallback onTapSearch;
  final VoidCallback onCollapse;
  final VoidCallback onClear;
  final ValueChanged<String> onChanged;
  final Future<void> Function([String? preset]) onSubmitAi;
  final VoidCallback onOpenFilter;
  final VoidCallback onOpenRefine;
  final VoidCallback? onRetry;
  final ValueChanged<MarketplaceService> onOpenService;
  final ValueChanged<MarketplaceService> onToggleShortlist;

  @override
  Widget build(BuildContext context) {
    final brief = aiResponse?.brief;
    final matches = aiResponse?.matches ?? const <AiMatchedServiceModel>[];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(
              child: DecoratedBox(
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(AppDesignTokens.radiusMd),
                  boxShadow: AppDesignTokens.subtleShadows,
                ),
                child: TextField(
                  controller: controller,
                  focusNode: focusNode,
                  textInputAction: TextInputAction.search,
                  onTap: onTapSearch,
                  onChanged: onChanged,
                  onSubmitted: (_) => onSubmitAi(),
                  decoration: InputDecoration(
                    hintText: 'Search services or describe your event...',
                    prefixIcon: const Icon(Icons.search_rounded),
                    suffixIcon: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        if (controller.text.isNotEmpty)
                          IconButton(
                            tooltip: 'Clear search',
                            icon: const Icon(Icons.clear_rounded, size: 18),
                            onPressed: onClear,
                          ),
                        IconButton(
                          tooltip: 'AI Event Discovery',
                          icon: Icon(
                            Icons.auto_awesome_rounded,
                            size: 19,
                            color: expanded || aiResponse != null
                                ? AppColors.primary
                                : AppColors.textSecondary,
                          ),
                          onPressed: () {
                            if (!expanded) {
                              onTapSearch();
                            } else if (controller.text.trim().isNotEmpty) {
                              onSubmitAi();
                            }
                          },
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 8),
            IconButton.filledTonal(
              tooltip: 'Filter services',
              onPressed: onOpenFilter,
              icon: Icon(
                Icons.tune_rounded,
                color: hasActiveFilters
                    ? AppColors.primary
                    : AppColors.textPrimary,
              ),
            ),
          ],
        ),
        AnimatedSize(
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOutCubic,
          alignment: Alignment.topCenter,
          child: !expanded
              ? const SizedBox.shrink()
              : Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: GlassCard(
                    enableBlur: true,
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            const Icon(
                              Icons.auto_awesome_rounded,
                              size: 16,
                              color: AppColors.primary,
                            ),
                            const SizedBox(width: 6),
                            Expanded(
                              child: Text(
                                'Smart Event Search',
                                style: Theme.of(context).textTheme.titleSmall,
                              ),
                            ),
                            if (brief != null && !aiLoading)
                              TextButton.icon(
                                onPressed: onOpenRefine,
                                icon: const Icon(Icons.tune_rounded, size: 15),
                                label: const Text('Refine'),
                              ),
                            IconButton(
                              tooltip: 'Collapse search',
                              visualDensity: VisualDensity.compact,
                              icon: const Icon(Icons.keyboard_arrow_up_rounded),
                              onPressed: onCollapse,
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          children: [
                            ActionChip(
                              avatar: const Icon(Icons.cake_outlined, size: 15),
                              label: const Text('Davao Birthday ₱35k'),
                              onPressed: aiLoading
                                  ? null
                                  : () => onSubmitAi(_birthdayPreset),
                            ),
                            ActionChip(
                              avatar: const Icon(Icons.favorite_border_rounded, size: 15),
                              label: const Text('Davao Wedding ₱180k'),
                              onPressed: aiLoading
                                  ? null
                                  : () => onSubmitAi(_weddingPreset),
                            ),
                            FilledButton.icon(
                              onPressed: aiLoading ? null : () => onSubmitAi(),
                              icon: const Icon(Icons.auto_awesome_rounded, size: 16),
                              label: const Text('Find Services'),
                            ),
                          ],
                        ),
                        if (aiValidationError != null) ...[
                          const SizedBox(height: 10),
                          Text(
                            aiValidationError!,
                            style: const TextStyle(
                              fontSize: 12.5,
                              color: AppColors.error,
                              fontWeight: FontWeight.w500,
                            ),
                          ),
                        ],
                        if (aiLoading) ...[
                          const SizedBox(height: 12),
                          const LinearProgressIndicator(minHeight: 3),
                          const SizedBox(height: 10),
                          const GlassSkeletonCard(height: 76),
                        ] else if (aiError != null) ...[
                          const SizedBox(height: 12),
                          AppErrorBanner(
                            message: aiError!,
                            onRetry: onRetry,
                          ),
                        ] else if (aiResponse != null) ...[
                          const SizedBox(height: 12),
                          if (brief != null)
                            Wrap(
                              spacing: 6,
                              runSpacing: 6,
                              children: [
                                if (brief.eventType != null)
                                  Chip(label: Text(brief.eventType!)),
                                if (brief.location != null)
                                  Chip(label: Text(brief.location!)),
                                if (brief.guestCount != null)
                                  Chip(label: Text('${brief.guestCount} guests')),
                                if (brief.budgetMaxPhp != null)
                                  Chip(
                                    label: Text(
                                      'Up to ${formatPhp(brief.budgetMaxPhp!)}',
                                    ),
                                  ),
                                if (brief.eventDate != null)
                                  Chip(
                                    label: Text(formatIsoDate(brief.eventDate!)),
                                  ),
                              ],
                            ),
                          const SizedBox(height: 10),
                          if (matches.isEmpty)
                            Padding(
                              padding: const EdgeInsets.symmetric(vertical: 8),
                              child: Row(
                                children: [
                                  const Expanded(
                                    child: Text(
                                      'No matching services found for these requirements.',
                                      style: TextStyle(
                                        fontSize: 13,
                                        color: AppColors.textSecondary,
                                      ),
                                    ),
                                  ),
                                  TextButton(
                                    onPressed: onOpenRefine,
                                    child: const Text('Refine'),
                                  ),
                                ],
                              ),
                            )
                          else
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  '${matches.length} matching service${matches.length == 1 ? '' : 's'}',
                                  style: Theme.of(context).textTheme.labelMedium,
                                ),
                                const SizedBox(height: 8),
                                for (var i = 0; i < matches.length; i++) ...[
                                  _AiMatchedServiceTile(
                                    match: matches[i],
                                    brief: brief,
                                    discovery: discovery,
                                    onOpenService: onOpenService,
                                    onToggleShortlist: onToggleShortlist,
                                  ),
                                  if (i < matches.length - 1)
                                    const SizedBox(height: 10),
                                ],
                              ],
                            ),
                        ],
                      ],
                    ),
                  ),
                ),
        ),
      ],
    );
  }
}

class _AiMatchedServiceTile extends StatelessWidget {
  const _AiMatchedServiceTile({
    required this.match,
    required this.brief,
    required this.discovery,
    required this.onOpenService,
    required this.onToggleShortlist,
  });

  final AiMatchedServiceModel match;
  final AiExtractedBriefModel? brief;
  final PreviewDiscoveryStore discovery;
  final ValueChanged<MarketplaceService> onOpenService;
  final ValueChanged<MarketplaceService> onToggleShortlist;

  @override
  Widget build(BuildContext context) {
    final service = match.toMarketplaceService(eventDate: brief?.eventDate);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MarketplaceServiceCard(
          service: service,
          compact: true,
          isShortlisted: discovery.isServiceShortlisted(service.id),
          onTap: () => onOpenService(service),
          onToggleShortlist: () => onToggleShortlist(service),
        ),
        if (match.matchReasons.isNotEmpty)
          Padding(
            padding: const EdgeInsets.fromLTRB(6, 4, 6, 0),
            child: Text(
              match.matchReasons.take(2).join(' • '),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                    color: AppColors.primary,
                    fontWeight: FontWeight.w500,
                  ),
            ),
          ),
      ],
    );
  }
}
