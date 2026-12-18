import 'package:flutter/material.dart';

import '../../features/marketplace/models/marketplace_models.dart';
import 'marketplace_catalog_repository.dart';

/// Isolated sample presentation catalog aligned with Handaan's backend schema.
/// Strictly separated from live Firestore and FastAPI records.
class PreviewMarketplaceCatalogRepository
    implements MarketplaceCatalogRepository {
  PreviewMarketplaceCatalogRepository._();

  static final PreviewMarketplaceCatalogRepository instance =
      PreviewMarketplaceCatalogRepository._();

  static const List<MarketplaceCategory> _categories = [
    MarketplaceCategory(
      id: 'cat-venues',
      slug: 'venues',
      name: 'Venues',
      description: 'Event pavilions, gardens, ballrooms, and private estates.',
      icon: Icons.villa_outlined,
    ),
    MarketplaceCategory(
      id: 'cat-catering',
      slug: 'catering',
      name: 'Catering',
      description: 'Banquet catering, packed party trays, and grazing tables.',
      icon: Icons.restaurant_outlined,
    ),
    MarketplaceCategory(
      id: 'cat-photo-video',
      slug: 'photo-video',
      name: 'Photo & Video',
      description: 'Event photography, coverage teams, and highlight films.',
      icon: Icons.camera_alt_outlined,
    ),
    MarketplaceCategory(
      id: 'cat-event-styling',
      slug: 'event-styling',
      name: 'Event Styling',
      description: 'Floral styling, balloons, backdrops, and tablescapes.',
      icon: Icons.auto_awesome_outlined,
    ),
    MarketplaceCategory(
      id: 'cat-entertainment',
      slug: 'entertainment',
      name: 'Entertainment',
      description: 'Live acoustic bands, string quartets, hosts, and DJs.',
      icon: Icons.music_note_outlined,
    ),
    MarketplaceCategory(
      id: 'cat-production',
      slug: 'production',
      name: 'Production',
      description: 'Audio systems, stage lighting, and LED setups.',
      icon: Icons.speaker_outlined,
    ),
  ];

  static const List<VendorPublicProfile> _vendors = [
    VendorPublicProfile(
      id: 'vendor-narra',
      businessName: 'Narra Events Estate & Kusina Group',
      businessEntityType: 'Corporation',
      operatingAddress: '88 Tagaytay Ridge Rd., Tagaytay City',
      serviceCoverage: 'Tagaytay, CALABARZON & Metro Manila',
      yearsInOperation: 9,
      averageRating: 4.9,
      totalReviews: 48,
      categoryNames: ['Venues', 'Catering', 'Entertainment'],
      portfolioHighlights: [
        'Glass-walled ridge pavilion for 300 guests',
        'Heritage 5-course Filipino banquet service',
        'Reception string & acoustic quartet repertoire',
      ],
      bio:
          'Heritage garden pavilion and culinary group serving weddings, debuts, and corporate milestones across Southern Luzon and NCR.',
    ),
    VendorPublicProfile(
      id: 'vendor-davao-harvest',
      businessName: 'Davao Harvest Kitchen & Catering',
      businessEntityType: 'Sole Proprietorship',
      operatingAddress: 'Torres St., Davao City',
      serviceCoverage: 'Davao City, Samal & Davao Region',
      yearsInOperation: 6,
      averageRating: 4.8,
      totalReviews: 62,
      categoryNames: ['Catering'],
      portfolioHighlights: [
        'Budget-friendly birthday & fiesta buffets (50–150 pax)',
        'Mindanao grilled specialties & dessert bars',
        'Uniformed buffet servers & chafing setup',
      ],
      bio:
          'Locally rooted Davao catering kitchen known for generous party packages sized cleanly for family birthdays and community celebrations.',
    ),
    VendorPublicProfile(
      id: 'vendor-apo-styling',
      businessName: 'Apo Bloom & Party Styling Co.',
      businessEntityType: 'Partnership',
      operatingAddress: 'Ecoland Dr., Davao City',
      serviceCoverage: 'Davao City & Nearby Provinces',
      yearsInOperation: 5,
      averageRating: 4.7,
      totalReviews: 39,
      categoryNames: ['Event Styling'],
      portfolioHighlights: [
        'Custom birthday backdrop & organic balloon garlands',
        'Tropical table centerpieces & welcome signage',
        'Debut & intimate wedding floral arches',
      ],
      bio:
          'Creative styling studio turning function halls and homes in Davao into vibrant themed spaces on accessible SME rates.',
    ),
    VendorPublicProfile(
      id: 'vendor-kadayawan-lens',
      businessName: 'Kadayawan Lens Studio',
      businessEntityType: 'Sole Proprietorship',
      operatingAddress: 'Obrero, Davao City',
      serviceCoverage: 'Davao City & Mindanao',
      yearsInOperation: 7,
      averageRating: 4.9,
      totalReviews: 54,
      categoryNames: ['Photo & Video'],
      portfolioHighlights: [
        '4-hour to full-day birthday & event photo coverage',
        'Curated high-resolution online gallery within 72 hours',
        'Optional same-day highlight reels',
      ],
      bio:
          'Documentary event photography team capturing candid celebrations across Davao City.',
    ),
    VendorPublicProfile(
      id: 'vendor-sampaguita',
      businessName: 'Sampaguita Atelier & Soundworks',
      businessEntityType: 'Corporation',
      operatingAddress: 'BGC, Taguig City, Metro Manila',
      serviceCoverage: 'Metro Manila & Luzon-wide',
      yearsInOperation: 8,
      averageRating: 4.8,
      totalReviews: 41,
      categoryNames: ['Event Styling', 'Production'],
      portfolioHighlights: [
        'Suspended ceiling floral installations',
        'Line array PA audio & intelligent stage lighting',
      ],
      bio:
          'Full-scale styling and technical production partner for corporate galas, debuts, and weddings across NCR and Luzon.',
    ),
  ];

  static const List<MarketplaceService> _services = [
    MarketplaceService(
      id: 'srv-davao-birthday-buffet',
      vendorId: 'vendor-davao-harvest',
      vendorName: 'Davao Harvest Kitchen & Catering',
      categorySlug: 'catering',
      categoryName: 'Catering',
      name: 'Mindanao Fiesta Buffet Package',
      description:
          '4-viand celebration buffet with rice, iced drinks, dessert bar, buffet skirting, and service staff sized for 50–150 guests in Davao City.',
      specialty: 'Birthdays & Family Celebrations',
      startingPricePhp: 220,
      pricingMethod: MarketplacePricingMethod.perPerson,
      unitLabel: 'pax',
      minUnits: 50,
      maxUnits: 200,
      serviceCoverage: 'Davao City & Samal',
      city: 'Davao City',
      province: 'Davao del Sur',
      region: 'Davao Region',
      averageRating: 4.8,
      reviewCount: 44,
      isFeatured: true,
      isPopular: true,
      additionalRequirements:
          'Final guest count due 5 days before the celebration.',
      availableDates: ['2026-12-19', '2026-12-20', '2026-12-27', '2027-01-10'],
      showcaseHighlights: [
        '4 main dishes + pasta/noodles + dessert cup',
        'Complete buffet tables, warmers, and serving crew',
      ],
      packages: [
        ServicePackageItem(
          id: 'pkg-davao-buffet-std',
          packageName: 'Celebration 4-Course Buffet',
          description: 'Standard party buffet priced per guest (min 50 pax).',
          pricePhp: 220,
          includedItems: [
            '4 main courses + steamed rice + iced tea',
            '2 uniformed buffet attendants for 4 hours',
            'Utensils, plates, and buffet table linens',
          ],
          exclusions: ['Venue rental and chair covers'],
        ),
      ],
    ),
    MarketplaceService(
      id: 'srv-apo-party-decor',
      vendorId: 'vendor-apo-styling',
      vendorName: 'Apo Bloom & Party Styling Co.',
      categorySlug: 'event-styling',
      categoryName: 'Event Styling',
      name: 'Themed Backdrop & Tablescape Styling',
      description:
          'Custom celebration backdrop panel, balloon/floral accent arch, welcome easel, and centerpiece styling for up to 10 guest tables.',
      specialty: 'Birthdays, Debuts & Intimate Parties',
      startingPricePhp: 8500,
      pricingMethod: MarketplacePricingMethod.perEvent,
      serviceCoverage: 'Davao City & Nearby Municipalities',
      city: 'Davao City',
      province: 'Davao del Sur',
      region: 'Davao Region',
      averageRating: 4.7,
      reviewCount: 29,
      isFeatured: true,
      isPopular: true,
      availableDates: ['2026-12-18', '2026-12-20', '2026-12-26'],
      showcaseHighlights: [
        'Customized 8ft celebration backdrop with name signage',
        'Organic balloon cluster + fresh accent blooms',
      ],
      packages: [
        ServicePackageItem(
          id: 'pkg-apo-essential',
          packageName: 'Essential Party Styling',
          description: 'Turnkey stage focal setup and 8 centerpiece accents.',
          pricePhp: 8500,
          includedItems: [
            'Customized 8ft photo backdrop & cake plinth',
            'Table runners & 8 floral/candle centerpieces',
            'On-site installation and teardown crew',
          ],
        ),
      ],
    ),
    MarketplaceService(
      id: 'srv-kadayawan-photo',
      vendorId: 'vendor-kadayawan-lens',
      vendorName: 'Kadayawan Lens Studio',
      categorySlug: 'photo-video',
      categoryName: 'Photo & Video',
      name: 'Essential Birthday & Event Photo Coverage',
      description:
          '4-hour single-photographer event coverage delivering 250+ color-graded photos in a private digital gallery.',
      specialty: 'Birthdays & Milestone Gatherings',
      startingPricePhp: 7500,
      pricingMethod: MarketplacePricingMethod.fixed,
      serviceCoverage: 'Davao City',
      city: 'Davao City',
      province: 'Davao del Sur',
      region: 'Davao Region',
      averageRating: 4.9,
      reviewCount: 37,
      isPopular: true,
      availableDates: ['2026-12-20', '2026-12-22', '2027-01-09'],
      showcaseHighlights: [
        '4 hours coverage with lead photographer',
        '48-hour 20-photo preview set',
      ],
      packages: [
        ServicePackageItem(
          id: 'pkg-kadayawan-4hr',
          packageName: '4-Hour Candid Coverage',
          description: 'Ideal for birthdays, christenings, and dinner parties.',
          pricePhp: 7500,
          includedItems: [
            '4 hours active coverage',
            '250+ edited high-resolution digital photos',
            'Shareable online album link',
          ],
        ),
      ],
    ),
    MarketplaceService(
      id: 'srv-grand-narra-pavilion',
      vendorId: 'vendor-narra',
      vendorName: 'Narra Events Estate & Kusina Group',
      categorySlug: 'venues',
      categoryName: 'Venues',
      name: 'Grand Narra Pavilion',
      description:
          'Glass-walled ridge pavilion with garden courtyard accommodating up to 300 guests in Tagaytay City.',
      specialty: 'Weddings & Receptions',
      startingPricePhp: 85000,
      pricingMethod: MarketplacePricingMethod.perEvent,
      serviceCoverage: 'Tagaytay City & Cavite',
      city: 'Tagaytay City',
      province: 'Cavite',
      region: 'CALABARZON',
      averageRating: 4.9,
      reviewCount: 31,
      isFeatured: true,
      isPopular: true,
      additionalRequirements: '50% reservation fee upon quotation acceptance.',
      availableDates: ['2026-12-20', '2027-01-17', '2027-02-14'],
      showcaseHighlights: [
        'Panoramic Taal-ridge garden courtyard',
        'Bridal holding suite & backup generator included',
      ],
      packages: [
        ServicePackageItem(
          id: 'pkg-narra-pav',
          packageName: 'Grand Narra Pavilion — Signature Package',
          description: 'Full-day venue access for milestone celebrations.',
          pricePhp: 85000,
          includedItems: [
            '5-hour main pavilion + garden ceremony access',
            'Basic house lighting, parking marshals & generator',
          ],
        ),
      ],
    ),
    MarketplaceService(
      id: 'srv-kusina-heritage-buffet',
      vendorId: 'vendor-narra',
      vendorName: 'Narra Events Estate & Kusina Group',
      categorySlug: 'catering',
      categoryName: 'Catering',
      name: 'Kusina Heritage Buffet',
      description:
          'Curated 5-course Filipino and continental banquet spread with uniformed banquet servers.',
      specialty: 'Weddings & Corporate Banquets',
      startingPricePhp: 950,
      pricingMethod: MarketplacePricingMethod.perPerson,
      unitLabel: 'pax',
      minUnits: 50,
      maxUnits: 500,
      serviceCoverage: 'Metro Manila & CALABARZON',
      city: 'Pasig City',
      province: 'Metro Manila',
      region: 'NCR',
      averageRating: 4.9,
      reviewCount: 25,
      isPopular: true,
      availableDates: ['2026-12-20', '2027-01-24'],
      showcaseHighlights: [
        '5-course heritage buffet + grazing appetizer station',
        'Full banquet tableware and trained waiters',
      ],
      packages: [
        ServicePackageItem(
          id: 'pkg-kusina-sig',
          packageName: 'Heritage 5-Course Banquet',
          description: 'Priced per guest (minimum 50 pax).',
          pricePhp: 950,
          includedItems: [
            'Soup, salad, 3 hot entrees, dessert & beverage bar',
            'VIP presidential table service',
          ],
        ),
      ],
    ),
    MarketplaceService(
      id: 'srv-harana-quartet',
      vendorId: 'vendor-narra',
      vendorName: 'Narra Events Estate & Kusina Group',
      categorySlug: 'entertainment',
      categoryName: 'Entertainment',
      name: 'Harana Live Quartet',
      description:
          'Ceremony strings and acoustic reception ensemble with customizable song repertoire.',
      specialty: 'Ceremonies & Cocktail Hours',
      startingPricePhp: 28000,
      pricingMethod: MarketplacePricingMethod.fixed,
      serviceCoverage: 'Metro Manila & Tagaytay',
      city: 'Makati City',
      province: 'Metro Manila',
      region: 'NCR',
      averageRating: 4.8,
      reviewCount: 19,
      availableDates: ['2026-12-20', '2027-02-07'],
      showcaseHighlights: [
        '4 conservatory-trained acoustic musicians',
        '3 custom song arrangements included',
      ],
      packages: [
        ServicePackageItem(
          id: 'pkg-harana-std',
          packageName: 'Ceremony & Reception Set',
          description: '2 sets of live music across ceremony and dinner.',
          pricePhp: 28000,
          includedItems: ['4 musicians', 'Up to 3 hours performance window'],
        ),
      ],
    ),
    MarketplaceService(
      id: 'srv-sampaguita-floral',
      vendorId: 'vendor-sampaguita',
      vendorName: 'Sampaguita Atelier & Soundworks',
      categorySlug: 'event-styling',
      categoryName: 'Event Styling',
      name: 'Sampaguita Floral & Event Styling',
      description:
          'Bespoke tropical floral arches, ceiling installations, and VIP tablescapes across Metro Manila & Southern Luzon.',
      specialty: 'Debuts & Weddings',
      startingPricePhp: 45000,
      pricingMethod: MarketplacePricingMethod.perEvent,
      serviceCoverage: 'Metro Manila & Southern Luzon',
      city: 'Taguig City',
      province: 'Metro Manila',
      region: 'NCR',
      averageRating: 4.8,
      reviewCount: 22,
      isFeatured: true,
      availableDates: ['2026-12-21', '2027-01-30'],
      showcaseHighlights: [
        'Fresh tropical floral ceremony arch & aisle markers',
        'Full reception stage ceiling swag & mood styling',
      ],
      packages: [
        ServicePackageItem(
          id: 'pkg-sampaguita-std',
          packageName: 'Bespoke Floral Reception Suite',
          description: 'Full ceremony and reception floral styling.',
          pricePhp: 45000,
          includedItems: ['Ceremony arch', 'Stage & ceiling styling', 'VIP tables'],
        ),
      ],
    ),
    MarketplaceService(
      id: 'srv-tala-audio',
      vendorId: 'vendor-sampaguita',
      vendorName: 'Sampaguita Atelier & Soundworks',
      categorySlug: 'production',
      categoryName: 'Production',
      name: 'Tala Lights & Stage Audio',
      description:
          'Line array PA sound system, intelligent moving heads, and dedicated audio technician.',
      specialty: 'Corporate Events & Concerts',
      startingPricePhp: 35000,
      pricingMethod: MarketplacePricingMethod.hourly,
      serviceCoverage: 'Luzon-wide',
      city: 'Quezon City',
      province: 'Metro Manila',
      region: 'NCR',
      averageRating: 4.7,
      reviewCount: 16,
      availableDates: ['2026-12-19', '2027-01-16'],
      showcaseHighlights: [
        '4-top PA system + dual subwoofers + wireless mics',
        '16 amber/RGBW par lights + technical crew',
      ],
      packages: [
        ServicePackageItem(
          id: 'pkg-tala-std',
          packageName: 'Event AV Production Base',
          description: '4-hour event audio & stage lighting package.',
          pricePhp: 35000,
          includedItems: ['PA Audio System', 'Lighting rig', '2 AV engineers'],
        ),
      ],
    ),
  ];

  @override
  List<MarketplaceCategory> getCategories() => _categories;

  @override
  List<MarketplaceService> getAllServices() => _services;

  @override
  List<MarketplaceService> getFeaturedServices() =>
      _services.where((s) => s.isFeatured).toList();

  @override
  List<MarketplaceService> getPopularServices() =>
      _services.where((s) => s.isPopular).toList();

  @override
  List<MarketplaceService> searchServices(MarketplaceSearchFilter filter) {
    final query = filter.query.trim().toLowerCase();
    final location = (filter.location ?? '').trim().toLowerCase();

    return _services.where((s) {
      if (filter.categorySlug != null && s.categorySlug != filter.categorySlug) {
        return false;
      }
      if (filter.pricingMethod != null &&
          s.pricingMethod != filter.pricingMethod) {
        return false;
      }
      if (filter.maxPricePhp != null &&
          s.startingPricePhp > filter.maxPricePhp!) {
        return false;
      }
      if (location.isNotEmpty) {
        final locText =
            '${s.city} ${s.province} ${s.region} ${s.serviceCoverage}'
                .toLowerCase();
        if (!locText.contains(location)) return false;
      }
      if (query.isNotEmpty) {
        final searchable =
            '${s.name} ${s.description} ${s.categoryName} ${s.specialty} ${s.vendorName} ${s.city} ${s.serviceCoverage}'
                .toLowerCase();
        if (!searchable.contains(query)) return false;
      }
      return true;
    }).toList();
  }

  @override
  List<MarketplaceCategory> getRelatedCategories(String? anchorCategorySlug) {
    if (anchorCategorySlug == null) return _categories.take(4).toList();
    return _categories
        .where((c) => c.slug != anchorCategorySlug)
        .take(4)
        .toList();
  }

  @override
  List<VendorPublicProfile> getSuggestedVendors({
    String? categorySlug,
    String? location,
  }) {
    if (categorySlug == null && (location == null || location.trim().isEmpty)) {
      return _vendors;
    }
    final loc = (location ?? '').trim().toLowerCase();
    final matchingVendorIds = _services
        .where(
          (s) =>
              (categorySlug == null || s.categorySlug == categorySlug) &&
              (loc.isEmpty ||
                  '${s.city} ${s.serviceCoverage}'.toLowerCase().contains(loc)),
        )
        .map((s) => s.vendorId)
        .toSet();
    final filtered = _vendors
        .where((v) => matchingVendorIds.contains(v.id))
        .toList();
    return filtered.isNotEmpty ? filtered : _vendors;
  }

  @override
  MarketplaceService? getServiceById(String id) {
    for (final s in _services) {
      if (s.id == id) return s;
    }
    return null;
  }

  @override
  VendorPublicProfile? getVendorById(String id) {
    for (final v in _vendors) {
      if (v.id == id) return v;
    }
    return null;
  }

  @override
  List<MarketplaceService> getServicesForVendor(String vendorId) =>
      _services.where((s) => s.vendorId == vendorId).toList();
}

/// In-memory discovery store tracking ONLY genuine user interactions
/// (`recentlyExplored`), shortlists, and lightweight event plan drafts.
class PreviewDiscoveryStore extends ChangeNotifier
    implements EventDiscoveryRepository {
  PreviewDiscoveryStore._();

  static final PreviewDiscoveryStore instance = PreviewDiscoveryStore._();

  /// Test helper constructor creating an isolated instance.
  factory PreviewDiscoveryStore.detached() => PreviewDiscoveryStore._();

  final List<String> _recentlyExploredIds = <String>[];
  final Set<String> _shortlistedServiceIds = <String>{};
  final Set<String> _shortlistedVendorIds = <String>{};
  EventPlanDraft _eventPlan = const EventPlanDraft(title: '', location: '');

  @override
  List<MarketplaceService> getRecentlyExplored(
    MarketplaceCatalogRepository catalog,
  ) {
    return _recentlyExploredIds
        .map(catalog.getServiceById)
        .whereType<MarketplaceService>()
        .toList();
  }

  @override
  void recordServiceExplored(String serviceId) {
    _recentlyExploredIds.remove(serviceId);
    _recentlyExploredIds.insert(0, serviceId);
    if (_recentlyExploredIds.length > 10) {
      _recentlyExploredIds.removeRange(10, _recentlyExploredIds.length);
    }
    notifyListeners();
  }

  @override
  Set<String> get shortlistedServiceIds =>
      Set<String>.unmodifiable(_shortlistedServiceIds);

  @override
  Set<String> get shortlistedVendorIds =>
      Set<String>.unmodifiable(_shortlistedVendorIds);

  @override
  bool isServiceShortlisted(String serviceId) =>
      _shortlistedServiceIds.contains(serviceId);

  @override
  bool isVendorShortlisted(String vendorId) =>
      _shortlistedVendorIds.contains(vendorId);

  @override
  void toggleShortlistService(String serviceId) {
    if (!_shortlistedServiceIds.add(serviceId)) {
      _shortlistedServiceIds.remove(serviceId);
    }
    notifyListeners();
  }

  @override
  void toggleShortlistVendor(String vendorId) {
    if (!_shortlistedVendorIds.add(vendorId)) {
      _shortlistedVendorIds.remove(vendorId);
    }
    notifyListeners();
  }

  @override
  EventPlanDraft get eventPlan => _eventPlan;

  @override
  void updateEventPlan({
    String? title,
    DateTime? targetDate,
    bool clearDate = false,
    String? location,
  }) {
    _eventPlan = _eventPlan.copyWith(
      title: title,
      targetDate: targetDate,
      clearDate: clearDate,
      location: location,
    );
    notifyListeners();
  }

  @override
  double computeShortlistSubtotal(MarketplaceCatalogRepository catalog) {
    var total = 0.0;
    for (final id in _shortlistedServiceIds) {
      final service = catalog.getServiceById(id);
      if (service != null) {
        total += service.startingPricePhp;
      }
    }
    return total;
  }

  @override
  void reset() {
    _recentlyExploredIds.clear();
    _shortlistedServiceIds.clear();
    _shortlistedVendorIds.clear();
    _eventPlan = const EventPlanDraft(title: '', location: '');
    notifyListeners();
  }
}

/// Deterministic rule-based frontend preview parser for natural-language event
/// discovery. Does not call any AI API or claim to be a live LLM.
class RuleBasedAiDiscoveryPreview implements AiDiscoveryPreviewEngine {
  const RuleBasedAiDiscoveryPreview();

  static const _eventTypeKeywords = <String, String>{
    'birthday': 'Birthday Celebration',
    'wedding': 'Wedding',
    'debut': 'Debut',
    'corporate': 'Corporate Event',
    'anniversary': 'Anniversary',
    'reunion': 'Family Reunion',
    'christening': 'Christening',
    'fiesta': 'Fiesta / Gathering',
  };

  static const _knownLocations = <String>[
    'Davao City',
    'Davao',
    'Metro Manila',
    'Manila',
    'Tagaytay',
    'Cavite',
    'Makati',
    'Pasig',
    'Taguig',
    'Quezon City',
    'Cebu',
    'Luzon',
  ];

  static const _categoryKeywords = <String, List<String>>{
    'catering': ['catering', 'food', 'buffet', 'menu', 'meal', 'dinner'],
    'event-styling': [
      'decor',
      'decoration',
      'decorations',
      'styling',
      'floral',
      'flowers',
      'balloon',
    ],
    'photo-video': [
      'photo',
      'photographer',
      'photography',
      'video',
      'videographer',
      'film',
    ],
    'venues': ['venue', 'pavilion', 'garden', 'hall', 'resort', 'location'],
    'entertainment': [
      'band',
      'music',
      'quartet',
      'host',
      'emcee',
      'dj',
      'singer',
    ],
    'production': ['sound', 'audio', 'lights', 'lighting', 'stage', 'led'],
  };

  @override
  ({AiEventBrief brief, List<AiServiceMatch> matches}) analyzeEventBrief(
    String prompt,
    MarketplaceCatalogRepository catalog,
  ) {
    final normalized = prompt.trim().toLowerCase();

    // Event Type
    String? eventType;
    for (final entry in _eventTypeKeywords.entries) {
      if (normalized.contains(entry.key)) {
        eventType = entry.value;
        break;
      }
    }

    // Guest Count (e.g. "80 people", "120 pax", "50 guests")
    int? guestCount;
    final guestMatch = RegExp(
      r'\b(\d{1,4})\s*(?:people|persons|guests|pax|attendees)\b',
      caseSensitive: false,
    ).firstMatch(prompt);
    if (guestMatch != null) {
      guestCount = int.tryParse(guestMatch.group(1) ?? '');
    }

    // Location
    String? location;
    for (final loc in _knownLocations) {
      if (normalized.contains(loc.toLowerCase())) {
        location = loc == 'Davao' ? 'Davao City' : loc;
        break;
      }
    }

    // Budget (supports ₱35,000 / PHP 35000 / 35k / budget 35000)
    double? budgetPhp;
    final pesoMatch = RegExp(
      r'(?:₱|php|budget(?:\s+is)?(?:\s+around)?)\s*([\d,]+(?:\.\d+)?)\s*(k)?',
      caseSensitive: false,
    ).firstMatch(prompt);
    if (pesoMatch != null) {
      final rawNum = (pesoMatch.group(1) ?? '').replaceAll(',', '');
      final parsed = double.tryParse(rawNum);
      if (parsed != null) {
        final hasK = (pesoMatch.group(2) ?? '').toLowerCase() == 'k';
        budgetPhp = hasK ? parsed * 1000 : parsed;
      }
    }

    // Requested Categories
    final requestedSlugs = <String>[];
    for (final entry in _categoryKeywords.entries) {
      if (entry.value.any((kw) => normalized.contains(kw))) {
        requestedSlugs.add(entry.key);
      }
    }

    // Missing / Ambiguous Info Detection
    final missing = <String>[];
    if (eventType == null) missing.add('Event type (e.g., birthday, wedding)');
    if (guestCount == null) missing.add('Estimated guest count');
    if (location == null) missing.add('City or province location');
    if (budgetPhp == null) missing.add('Target budget in PHP');
    if (requestedSlugs.isEmpty) {
      missing.add('Specific service categories needed');
    }
    if (!RegExp(
      r'\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|202\d)\b',
      caseSensitive: false,
    ).hasMatch(prompt)) {
      missing.add('Preferred event date');
    }

    final brief = AiEventBrief(
      rawPrompt: prompt.trim(),
      eventType: eventType,
      guestCount: guestCount,
      location: location,
      budgetPhp: budgetPhp,
      requestedCategorySlugs: requestedSlugs,
      missingInformation: missing,
    );

    // Match & rank marketplace preview services honestly against extracted criteria
    final matches = <AiServiceMatch>[];
    for (final service in catalog.getAllServices()) {
      var score = 0;
      final reasons = <String>[];
      final estimatedCost = service.estimateForGuests(guestCount);

      if (requestedSlugs.contains(service.categorySlug)) {
        score += 4;
        reasons.add('Matches requested ${service.categoryName}');
      }

      if (location != null) {
        final cov =
            '${service.city} ${service.province} ${service.region} ${service.serviceCoverage}'
                .toLowerCase();
        if (cov.contains(location.toLowerCase())) {
          score += 4;
          reasons.add('Covers $location (${service.serviceCoverage})');
        }
      }

      if (eventType != null) {
        final firstWord = eventType.split(' ').first.toLowerCase();
        if (service.specialty.toLowerCase().contains(firstWord) ||
            service.description.toLowerCase().contains(firstWord)) {
          score += 2;
          reasons.add('Suited for $eventType');
        }
      }

      if (budgetPhp != null) {
        if (estimatedCost <= budgetPhp) {
          score += 2;
          reasons.add(
            guestCount != null &&
                    service.pricingMethod == MarketplacePricingMethod.perPerson
                ? 'Est. ${formatPhp(estimatedCost)} for $guestCount pax fits ${formatPhp(budgetPhp)} budget'
                : 'Starting rate ${formatPhp(estimatedCost)} fits ${formatPhp(budgetPhp)} budget',
          );
        }
      }

      // Only recommend services that match at least category or location
      final matchesCategoryOrLocation =
          requestedSlugs.contains(service.categorySlug) ||
          (location != null &&
              '${service.city} ${service.serviceCoverage}'
                  .toLowerCase()
                  .contains(location.toLowerCase()));

      if (matchesCategoryOrLocation && score > 0) {
        matches.add(
          AiServiceMatch(
            service: service,
            score: score,
            matchReasons: reasons,
            estimatedCostPhp: estimatedCost,
          ),
        );
      }
    }

    matches.sort((a, b) => b.score.compareTo(a.score));

    return (brief: brief, matches: matches);
  }
}
