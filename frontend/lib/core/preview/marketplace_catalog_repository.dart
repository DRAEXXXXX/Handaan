import '../../features/marketplace/models/marketplace_models.dart';

/// Filter criteria for marketplace service exploration.
class MarketplaceSearchFilter {
  const MarketplaceSearchFilter({
    this.query = '',
    this.categorySlug,
    this.location,
    this.maxPricePhp,
    this.pricingMethod,
  });

  final String query;
  final String? categorySlug;
  final String? location;
  final double? maxPricePhp;
  final MarketplacePricingMethod? pricingMethod;

  bool get hasActiveFilters =>
      query.trim().isNotEmpty ||
      categorySlug != null ||
      (location != null && location!.trim().isNotEmpty) ||
      maxPricePhp != null ||
      pricingMethod != null;

  MarketplaceSearchFilter copyWith({
    String? query,
    String? categorySlug,
    bool clearCategory = false,
    String? location,
    bool clearLocation = false,
    double? maxPricePhp,
    bool clearMaxPrice = false,
    MarketplacePricingMethod? pricingMethod,
    bool clearPricingMethod = false,
  }) {
    return MarketplaceSearchFilter(
      query: query ?? this.query,
      categorySlug: clearCategory ? null : (categorySlug ?? this.categorySlug),
      location: clearLocation ? null : (location ?? this.location),
      maxPricePhp: clearMaxPrice ? null : (maxPricePhp ?? this.maxPricePhp),
      pricingMethod: clearPricingMethod
          ? null
          : (pricingMethod ?? this.pricingMethod),
    );
  }
}

/// Contract for browsing approved marketplace categories, services, and vendors.
/// Future live FastAPI/Firestore integrations will implement this interface.
abstract interface class MarketplaceCatalogRepository {
  List<MarketplaceCategory> getCategories();
  List<MarketplaceService> getAllServices();
  List<MarketplaceService> getFeaturedServices();
  List<MarketplaceService> getPopularServices();
  List<MarketplaceService> searchServices(MarketplaceSearchFilter filter);
  List<MarketplaceCategory> getRelatedCategories(String? anchorCategorySlug);
  List<VendorPublicProfile> getSuggestedVendors({
    String? categorySlug,
    String? location,
  });
  MarketplaceService? getServiceById(String id);
  VendorPublicProfile? getVendorById(String id);
  List<MarketplaceService> getServicesForVendor(String vendorId);
}

/// Contract for tracking user exploration, shortlists, and lightweight plans.
abstract interface class EventDiscoveryRepository {
  List<MarketplaceService> getRecentlyExplored(
    MarketplaceCatalogRepository catalog,
  );
  void recordServiceExplored(String serviceId);

  Set<String> get shortlistedServiceIds;
  Set<String> get shortlistedVendorIds;
  bool isServiceShortlisted(String serviceId);
  bool isVendorShortlisted(String vendorId);
  void toggleShortlistService(String serviceId);
  void toggleShortlistVendor(String vendorId);

  EventPlanDraft get eventPlan;
  void updateEventPlan({
    String? title,
    DateTime? targetDate,
    bool clearDate = false,
    String? location,
  });
  double computeShortlistSubtotal(MarketplaceCatalogRepository catalog);
  void reset();
}

/// Contract for natural-language event parsing and service matching.
/// Replaced by a free/open-source-compatible LLM backend when available.
abstract interface class AiDiscoveryPreviewEngine {
  ({AiEventBrief brief, List<AiServiceMatch> matches}) analyzeEventBrief(
    String prompt,
    MarketplaceCatalogRepository catalog,
  );
}
