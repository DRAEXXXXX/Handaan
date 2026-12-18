import 'marketplace_models.dart';

/// Maps backend `PricingMethod` string to [MarketplacePricingMethod].
MarketplacePricingMethod pricingMethodFromApiString(String? raw) {
  final normalized = (raw ?? '').trim().toLowerCase();
  for (final method in MarketplacePricingMethod.values) {
    if (method.value == normalized) {
      return method;
    }
  }
  return MarketplacePricingMethod.fixed;
}

double? _toNullableDouble(dynamic value) {
  if (value == null) return null;
  if (value is num) return value.toDouble();
  return double.tryParse(value.toString());
}

int? _toNullableInt(dynamic value) {
  if (value == null) return null;
  if (value is int) return value;
  if (value is num) return value.toInt();
  return int.tryParse(value.toString());
}

DateTime? _toNullableDate(dynamic value) {
  if (value == null) return null;
  final text = value.toString().trim();
  if (text.isEmpty) return null;
  return DateTime.tryParse(text);
}

List<String> _toStringList(dynamic value) {
  if (value is! List) return const [];
  return value
      .map((item) => item?.toString().trim() ?? '')
      .where((item) => item.isNotEmpty)
      .toList();
}

String formatIsoDate(DateTime date) {
  final y = date.year.toString().padLeft(4, '0');
  final m = date.month.toString().padLeft(2, '0');
  final d = date.day.toString().padLeft(2, '0');
  return '$y-$m-$d';
}

/// Structured event brief returned by `POST /api/marketplace/ai-discover`
/// and `/api/marketplace/ai-discover/refine`.
class AiExtractedBriefModel {
  const AiExtractedBriefModel({
    this.eventType,
    this.requiredCategories = const [],
    this.location,
    this.city,
    this.budgetMinPhp,
    this.budgetMaxPhp,
    this.guestCount,
    this.eventDate,
    this.ambiguousFields = const [],
    this.missingFields = const [],
    this.clarificationPrompts = const [],
    this.confidenceNotes = const [],
  });

  final String? eventType;
  final List<String> requiredCategories;
  final String? location;
  final String? city;
  final double? budgetMinPhp;
  final double? budgetMaxPhp;
  final int? guestCount;
  final DateTime? eventDate;
  final List<String> ambiguousFields;
  final List<String> missingFields;
  final List<String> clarificationPrompts;
  final List<String> confidenceNotes;

  factory AiExtractedBriefModel.fromJson(Map<String, dynamic> json) {
    return AiExtractedBriefModel(
      eventType: json['event_type']?.toString(),
      requiredCategories: _toStringList(json['required_categories']),
      location: json['location']?.toString(),
      city: json['city']?.toString(),
      budgetMinPhp: _toNullableDouble(json['budget_min_php']),
      budgetMaxPhp: _toNullableDouble(json['budget_max_php']),
      guestCount: _toNullableInt(json['guest_count']),
      eventDate: _toNullableDate(json['event_date']),
      ambiguousFields: _toStringList(json['ambiguous_fields']),
      missingFields: _toStringList(json['missing_fields']),
      clarificationPrompts: _toStringList(json['clarification_prompts']),
      confidenceNotes: _toStringList(json['confidence_notes']),
    );
  }

  Map<String, dynamic> toJson() {
    return <String, dynamic>{
      'event_type': eventType,
      'required_categories': requiredCategories,
      'location': location,
      'city': city,
      'budget_min_php': budgetMinPhp?.toStringAsFixed(2),
      'budget_max_php': budgetMaxPhp?.toStringAsFixed(2),
      'guest_count': guestCount,
      'event_date': eventDate != null ? formatIsoDate(eventDate!) : null,
      'ambiguous_fields': ambiguousFields,
      'missing_fields': missingFields,
      'clarification_prompts': clarificationPrompts,
      'confidence_notes': confidenceNotes,
    };
  }
}

/// Request payload for `POST /api/marketplace/ai-discover/refine`.
class AiCriteriaRefinePayload {
  const AiCriteriaRefinePayload({
    this.eventType,
    this.requiredCategories = const [],
    this.location,
    this.city,
    this.budgetMinPhp,
    this.budgetMaxPhp,
    this.guestCount,
    this.eventDate,
    this.previousBrief,
  });

  final String? eventType;
  final List<String> requiredCategories;
  final String? location;
  final String? city;
  final double? budgetMinPhp;
  final double? budgetMaxPhp;
  final int? guestCount;
  final DateTime? eventDate;
  final AiExtractedBriefModel? previousBrief;

  Map<String, dynamic> toJson() {
    return <String, dynamic>{
      if (eventType != null && eventType!.trim().isNotEmpty)
        'event_type': eventType!.trim(),
      'required_categories': requiredCategories,
      if (location != null && location!.trim().isNotEmpty)
        'location': location!.trim(),
      if (city != null && city!.trim().isNotEmpty) 'city': city!.trim(),
      if (budgetMinPhp != null)
        'budget_min_php': budgetMinPhp!.toStringAsFixed(2),
      if (budgetMaxPhp != null)
        'budget_max_php': budgetMaxPhp!.toStringAsFixed(2),
      if (guestCount != null) 'guest_count': guestCount,
      if (eventDate != null) 'event_date': formatIsoDate(eventDate!),
      if (previousBrief != null) 'previous_brief': previousBrief!.toJson(),
    };
  }
}

/// SQL-grounded service recommendation returned by the discovery API.
class AiMatchedServiceModel {
  const AiMatchedServiceModel({
    required this.serviceId,
    required this.vendorId,
    required this.vendorName,
    required this.categoryId,
    required this.categoryName,
    required this.categorySlug,
    required this.name,
    required this.specialty,
    required this.startingPricePhp,
    required this.pricingMethod,
    required this.serviceCoverage,
    required this.matchScore,
    required this.matchReasons,
    this.isAvailableOnDate,
    this.imageUrl,
  });

  final String serviceId;
  final String vendorId;
  final String vendorName;
  final String categoryId;
  final String categoryName;
  final String categorySlug;
  final String name;
  final String specialty;
  final double startingPricePhp;
  final MarketplacePricingMethod pricingMethod;
  final String serviceCoverage;
  final bool? isAvailableOnDate;
  final double matchScore;
  final List<String> matchReasons;
  final String? imageUrl;

  factory AiMatchedServiceModel.fromJson(Map<String, dynamic> json) {
    final rawImg = (json['image_url'] ?? json['primary_image_url'])
        ?.toString()
        .trim();
    return AiMatchedServiceModel(
      serviceId: (json['service_id'] ?? '').toString(),
      vendorId: (json['vendor_id'] ?? '').toString(),
      vendorName: (json['vendor_name'] ?? 'Approved Vendor').toString(),
      categoryId: (json['category_id'] ?? '').toString(),
      categoryName: (json['category_name'] ?? 'Event Service').toString(),
      categorySlug: (json['category_slug'] ?? 'general').toString(),
      name: (json['name'] ?? '').toString(),
      specialty: (json['specialty'] ?? '').toString(),
      startingPricePhp: _toNullableDouble(json['starting_price']) ?? 0,
      pricingMethod: pricingMethodFromApiString(
        json['pricing_method']?.toString(),
      ),
      serviceCoverage: (json['service_coverage'] ?? 'Philippines').toString(),
      isAvailableOnDate: json['is_available_on_date'] is bool
          ? json['is_available_on_date'] as bool
          : null,
      matchScore: _toNullableDouble(json['match_score']) ?? 0,
      matchReasons: _toStringList(json['match_reasons']),
      imageUrl: (rawImg != null && rawImg.isNotEmpty) ? rawImg : null,
    );
  }

  double estimatedCostPhp(int? guestCount) {
    if (pricingMethod == MarketplacePricingMethod.perPerson &&
        guestCount != null &&
        guestCount > 0) {
      return startingPricePhp * guestCount;
    }
    return startingPricePhp;
  }

  /// Maps this SQL-grounded recommendation into [MarketplaceService] for
  /// seamless navigation to [ServiceDetailScreen] and shortlist actions.
  MarketplaceService toMarketplaceService({DateTime? eventDate}) {
    final cityToken = serviceCoverage.split(',').first.trim();
    return MarketplaceService(
      id: serviceId,
      vendorId: vendorId,
      vendorName: vendorName,
      categorySlug: categorySlug,
      categoryName: categoryName,
      name: name,
      description: specialty.isNotEmpty ? specialty : name,
      specialty: specialty,
      startingPricePhp: startingPricePhp,
      pricingMethod: pricingMethod,
      serviceCoverage: serviceCoverage,
      city: cityToken.isNotEmpty ? cityToken : serviceCoverage,
      province: serviceCoverage,
      region: 'Philippines',
      averageRating: 0,
      reviewCount: 0,
      packages: const [],
      availableDates: (isAvailableOnDate == true && eventDate != null)
          ? [formatIsoDate(eventDate)]
          : const [],
      showcaseHighlights: [
        if (specialty.isNotEmpty) specialty,
        ...matchReasons,
      ],
      imageUrl: imageUrl,
      isSamplePreview: false,
    );
  }
}

/// Complete response from `POST /api/marketplace/ai-discover`
/// and `POST /api/marketplace/ai-discover/refine`.
class AiDiscoverResponseModel {
  const AiDiscoverResponseModel({
    required this.query,
    required this.extractionMode,
    required this.providerName,
    required this.brief,
    required this.matches,
    this.fallbackReason,
    this.advisoryNote =
        'AI suggestions assist service discovery only; availability and pricing must be verified before inquiry or booking.',
  });

  final String query;
  final String extractionMode;
  final String providerName;
  final AiExtractedBriefModel brief;
  final List<AiMatchedServiceModel> matches;
  final String? fallbackReason;
  final String advisoryNote;

  factory AiDiscoverResponseModel.fromJson(Map<String, dynamic> json) {
    final rawBrief = json['brief'];
    final rawMatches = json['matches'] as List? ?? const [];
    return AiDiscoverResponseModel(
      query: (json['query'] ?? '').toString(),
      extractionMode: (json['extraction_mode'] ?? 'deterministic').toString(),
      providerName: (json['provider_name'] ?? 'disabled').toString(),
      brief: rawBrief is Map<String, dynamic>
          ? AiExtractedBriefModel.fromJson(rawBrief)
          : const AiExtractedBriefModel(),
      matches: rawMatches
          .whereType<Map<String, dynamic>>()
          .map(AiMatchedServiceModel.fromJson)
          .toList(),
      fallbackReason: json['fallback_reason']?.toString(),
      advisoryNote:
          (json['advisory_note'] ??
                  'AI suggestions assist service discovery only; availability and pricing must be verified before inquiry or booking.')
              .toString(),
    );
  }
}
