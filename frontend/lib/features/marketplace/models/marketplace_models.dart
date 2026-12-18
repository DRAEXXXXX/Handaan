import 'package:flutter/material.dart';

/// Pricing calculation modes aligned with backend `PricingMethod` enum.
enum MarketplacePricingMethod {
  fixed('fixed', 'Fixed Rate', 'event'),
  hourly('hourly', 'Hourly Rate', 'hour'),
  perPerson('per_person', 'Per Person', 'pax'),
  perEvent('per_event', 'Per Event', 'event'),
  customQuotation('custom_quotation', 'Custom Quotation', 'quote');

  const MarketplacePricingMethod(this.value, this.label, this.defaultUnit);
  final String value;
  final String label;
  final String defaultUnit;
}

/// Service category aligned with backend `ServiceCategory`.
class MarketplaceCategory {
  const MarketplaceCategory({
    required this.id,
    required this.slug,
    required this.name,
    required this.description,
    required this.icon,
  });

  final String id;
  final String slug;
  final String name;
  final String description;
  final IconData icon;
}

/// Structured package tier aligned with backend `ServicePackage`.
class ServicePackageItem {
  const ServicePackageItem({
    required this.id,
    required this.packageName,
    required this.description,
    required this.pricePhp,
    required this.includedItems,
    this.exclusions = const [],
  });

  final String id;
  final String packageName;
  final String description;
  final double pricePhp;
  final List<String> includedItems;
  final List<String> exclusions;
}

/// Public SME vendor storefront summary aligned with `VendorProfile`.
/// Contains zero confidential tax, permit number, or payout credential fields.
class VendorPublicProfile {
  const VendorPublicProfile({
    required this.id,
    required this.businessName,
    required this.businessEntityType,
    required this.operatingAddress,
    required this.serviceCoverage,
    required this.yearsInOperation,
    required this.averageRating,
    required this.totalReviews,
    required this.categoryNames,
    required this.portfolioHighlights,
    required this.bio,
    this.isSamplePreview = true,
  });

  final String id;
  final String businessName;
  final String businessEntityType;
  final String operatingAddress;
  final String serviceCoverage;
  final int yearsInOperation;
  final double averageRating;
  final int totalReviews;
  final List<String> categoryNames;
  final List<String> portfolioHighlights;
  final String bio;
  final bool isSamplePreview;
}

/// Public approved marketplace service listing aligned with backend `Service`.
class MarketplaceService {
  const MarketplaceService({
    required this.id,
    required this.vendorId,
    required this.vendorName,
    required this.categorySlug,
    required this.categoryName,
    required this.name,
    required this.description,
    required this.specialty,
    required this.startingPricePhp,
    required this.pricingMethod,
    required this.serviceCoverage,
    required this.city,
    required this.province,
    required this.region,
    required this.averageRating,
    required this.reviewCount,
    required this.packages,
    required this.availableDates,
    required this.showcaseHighlights,
    this.unitLabel,
    this.minUnits,
    this.maxUnits,
    this.additionalRequirements,
    this.imageUrl,
    this.isFeatured = false,
    this.isPopular = false,
    this.isSamplePreview = true,
  });

  final String id;
  final String vendorId;
  final String vendorName;
  final String categorySlug;
  final String categoryName;
  final String name;
  final String description;
  final String specialty;
  final double startingPricePhp;
  final MarketplacePricingMethod pricingMethod;
  final String serviceCoverage;
  final String city;
  final String province;
  final String region;
  final double averageRating;
  final int reviewCount;
  final List<ServicePackageItem> packages;
  final List<String> availableDates;
  final List<String> showcaseHighlights;
  final String? unitLabel;
  final int? minUnits;
  final int? maxUnits;
  final String? additionalRequirements;
  final String? imageUrl;
  final bool isFeatured;
  final bool isPopular;
  final bool isSamplePreview;

  String get displayUnit => unitLabel ?? pricingMethod.defaultUnit;

  /// Estimates cost when a guest count is known (especially for per-person items).
  double estimateForGuests(int? guestCount) {
    if (pricingMethod == MarketplacePricingMethod.perPerson &&
        guestCount != null &&
        guestCount > 0) {
      final effectiveGuests = minUnits != null && guestCount < minUnits!
          ? minUnits!
          : guestCount;
      return startingPricePhp * effectiveGuests;
    }
    return startingPricePhp;
  }
}

/// Structured output extracted from a natural-language event description.
class AiEventBrief {
  const AiEventBrief({
    required this.rawPrompt,
    required this.requestedCategorySlugs,
    required this.missingInformation,
    this.eventType,
    this.guestCount,
    this.location,
    this.budgetPhp,
  });

  final String rawPrompt;
  final String? eventType;
  final int? guestCount;
  final String? location;
  final double? budgetPhp;
  final List<String> requestedCategorySlugs;
  final List<String> missingInformation;
}

/// Single marketplace service suggestion paired with match reasoning.
class AiServiceMatch {
  const AiServiceMatch({
    required this.service,
    required this.score,
    required this.matchReasons,
    required this.estimatedCostPhp,
  });

  final MarketplaceService service;
  final int score;
  final List<String> matchReasons;
  final double estimatedCostPhp;
}

/// Lightweight Event Coordinator plan preview (shortlist organization only).
class EventPlanDraft {
  const EventPlanDraft({
    required this.title,
    required this.location,
    this.targetDate,
  });

  final String title;
  final DateTime? targetDate;
  final String location;

  EventPlanDraft copyWith({
    String? title,
    DateTime? targetDate,
    bool clearDate = false,
    String? location,
  }) {
    return EventPlanDraft(
      title: title ?? this.title,
      targetDate: clearDate ? null : (targetDate ?? this.targetDate),
      location: location ?? this.location,
    );
  }
}

/// Simple currency formatter (`₱1,250` / `₱35,000`).
String formatPhp(double amount) {
  final rounded = amount.round();
  final digits = rounded.toString();
  final buffer = StringBuffer();
  for (var i = 0; i < digits.length; i++) {
    final posFromRight = digits.length - i;
    if (i > 0 && posFromRight % 3 == 0) {
      buffer.write(',');
    }
    buffer.write(digits[i]);
  }
  return '₱${buffer.toString()}';
}
