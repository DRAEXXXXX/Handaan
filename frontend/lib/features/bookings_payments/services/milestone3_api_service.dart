import '../../../core/preview/marketplace_catalog_repository.dart';
import '../../../core/services/handaan_api_client.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../models/milestone3_models.dart';

/// Authenticated & public API service for Milestone 3 marketplace, inquiries,
/// bookings, Xendit sandbox checkout verification, and approved vendor portal.
class Milestone3ApiService {
  Milestone3ApiService({HandaanApiClient? client})
    : _client = client ?? HandaanApiClient();

  static final Milestone3ApiService instance = Milestone3ApiService();

  final HandaanApiClient _client;

  // ------------------------------------------------------------------
  // Public Marketplace Read Bridge
  // ------------------------------------------------------------------

  Future<List<MarketplaceCategory>> fetchCategories() async {
    final rows = await _client.getList(
      '/api/marketplace/categories',
      requireAuth: false,
    );
    return rows
        .whereType<Map<String, dynamic>>()
        .map(categoryFromBackendJson)
        .toList();
  }

  Future<List<MarketplaceService>> fetchPublicServices({
    String? categorySlug,
    String? pricingMethod,
    String? query,
  }) async {
    final params = <String, String>{};
    if (categorySlug != null && categorySlug.isNotEmpty) {
      params['category_slug'] = categorySlug;
    }
    if (pricingMethod != null && pricingMethod.isNotEmpty) {
      params['pricing_method'] = pricingMethod;
    }
    if (query != null && query.trim().isNotEmpty) {
      params['q'] = query.trim();
    }
    final rows = await _client.getList(
      '/api/marketplace/services',
      query: params,
      requireAuth: false,
    );
    return rows
        .whereType<Map<String, dynamic>>()
        .map(marketplaceServiceFromBackendJson)
        .toList();
  }

  // ------------------------------------------------------------------
  // Customer Events, Inquiries & Quotations
  // ------------------------------------------------------------------

  Future<List<CustomerEventModel>> listCustomerEvents() async {
    final rows = await _client.getList('/api/events');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(CustomerEventModel.fromJson)
        .toList();
  }

  Future<List<ServiceInquiryModel>> listCustomerInquiries() async {
    final rows = await _client.getList('/api/inquiries');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(ServiceInquiryModel.fromJson)
        .toList();
  }

  Future<ServiceInquiryModel> createCustomInquiry({
    required String eventType,
    required String eventDate,
    required String eventLocationSummary,
    required List<String> requestedCategories,
    String? serviceId,
    String? serviceCategoryName,
    String? serviceNotes,
    double? budgetAmount,
    required String description,
    String? eventId,
    String? eventName,
    int expectedAttendees = 80,
  }) async {
    final payload = <String, dynamic>{
      'event_type': eventType,
      'event_date': eventDate,
      'event_location_summary': eventLocationSummary,
      'requested_categories': requestedCategories,
      'description': description,
      'event_id': ?eventId,
      if (eventId == null && eventName != null && eventName.trim().isNotEmpty)
        'event': {
          'event_type': eventType,
          'event_name': eventName.trim(),
          'event_date': eventDate,
          'expected_attendees': expectedAttendees,
          'city': eventLocationSummary,
          'province': 'Philippines',
        },
      'budget_amount': ?(budgetAmount != null && budgetAmount > 0 ? budgetAmount : null),
      if (serviceId != null)
        'requested_services': [
          {
            'service_id': serviceId,
            'service_category_name':
                serviceCategoryName ?? requestedCategories.first,
            if (serviceNotes != null && serviceNotes.trim().isNotEmpty)
              'notes': serviceNotes.trim(),
          },
        ],
    };
    final res = await _client.post('/api/inquiries', body: payload);
    return ServiceInquiryModel.fromJson(res);
  }

  Future<ServiceInquiryModel> cancelInquiry(String inquiryId) async {
    final res = await _client.post('/api/inquiries/$inquiryId/cancel');
    return ServiceInquiryModel.fromJson(res);
  }

  Future<BookingModel> acceptQuotation(String quotationId) async {
    final res = await _client.post('/api/quotations/$quotationId/accept');
    return BookingModel.fromJson(res);
  }

  Future<QuotationModel> declineQuotation(String quotationId) async {
    final res = await _client.post('/api/quotations/$quotationId/decline');
    return QuotationModel.fromJson(res);
  }

  // ------------------------------------------------------------------
  // Customer Direct Bookings & Payments
  // ------------------------------------------------------------------

  Future<BookingModel> createDirectBooking({
    required String serviceId,
    String? servicePackageId,
    required String serviceDate,
    int quantity = 1,
    String? eventId,
    String? eventName,
    String eventType = 'other',
    int expectedAttendees = 50,
    String city = 'Metro Manila',
    String? requirementNotes,
  }) async {
    final payload = <String, dynamic>{
      'service_id': serviceId,
      'service_date': serviceDate,
      'quantity': quantity,
      if (servicePackageId != null && servicePackageId.isNotEmpty)
        'service_package_id': servicePackageId,
      'event_id': ?eventId,
      if (eventId == null && eventName != null && eventName.trim().isNotEmpty)
        'event': {
          'event_type': eventType,
          'event_name': eventName.trim(),
          'event_date': serviceDate,
          'expected_attendees': expectedAttendees,
          'city': city,
          'province': 'Philippines',
        },
      if (requirementNotes != null && requirementNotes.trim().isNotEmpty)
        'requirement_notes': requirementNotes.trim(),
    };
    final res = await _client.post('/api/bookings/direct', body: payload);
    return BookingModel.fromJson(res);
  }

  Future<List<BookingModel>> listCustomerBookings() async {
    final rows = await _client.getList('/api/bookings');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(BookingModel.fromJson)
        .toList();
  }

  Future<BookingModel> cancelCustomerBooking(
    String bookingId, {
    String? reason,
  }) async {
    final res = await _client.post(
      '/api/bookings/$bookingId/cancel',
      body: {'reason': ?(reason != null && reason.isNotEmpty ? reason : null)},
    );
    return BookingModel.fromJson(res);
  }

  Future<PaymentSessionModel> initiateXenditPayment(
    String bookingId, {
    String paymentMethod = 'xendit_qrph',
  }) async {
    final res = await _client.post(
      '/api/bookings/$bookingId/payments/xendit',
      body: {'payment_method': paymentMethod},
    );
    return PaymentSessionModel.fromJson(res);
  }

  Future<PaymentSessionModel> verifyPaymentStatus(String paymentId) async {
    final res = await _client.post('/api/payments/$paymentId/verify');
    return PaymentSessionModel.fromJson(res);
  }

  Future<List<TransactionRecordModel>> listCustomerTransactions() async {
    final rows = await _client.getList('/api/transactions');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(TransactionRecordModel.fromJson)
        .toList();
  }

  Future<RefundRecordModel> requestBookingRefund(
    String bookingId, {
    required String reason,
  }) async {
    final res = await _client.post(
      '/api/bookings/$bookingId/refund-requests',
      body: {'reason': reason},
    );
    return RefundRecordModel.fromJson(res);
  }

  Future<List<RefundRecordModel>> listMyRefunds() async {
    final rows = await _client.getList('/api/refunds/my');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(RefundRecordModel.fromJson)
        .toList();
  }

  // ------------------------------------------------------------------
  // Approved Vendor Portal
  // ------------------------------------------------------------------

  Future<VendorDashboardSummaryModel> fetchVendorDashboard() async {
    final res = await _client.get('/api/vendor/dashboard');
    return VendorDashboardSummaryModel.fromJson(res);
  }

  Future<List<MarketplaceService>> listVendorServices() async {
    final rows = await _client.getList('/api/vendor/services');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(marketplaceServiceFromBackendJson)
        .toList();
  }

  Future<MarketplaceService> createVendorService({
    required String categoryId,
    required String name,
    required String description,
    required String specialty,
    required double startingPrice,
    required String pricingMethod,
    required String serviceCoverage,
    String? additionalRequirements,
  }) async {
    final res = await _client.post(
      '/api/vendor/services',
      body: {
        'category_id': categoryId,
        'name': name,
        'description': description,
        'specialty': specialty,
        'starting_price': startingPrice,
        'pricing_method': pricingMethod,
        'service_coverage': serviceCoverage,
        if (additionalRequirements != null &&
            additionalRequirements.trim().isNotEmpty)
          'additional_requirements': additionalRequirements.trim(),
      },
    );
    return marketplaceServiceFromBackendJson(res);
  }

  Future<MarketplaceService> updateVendorServiceStatus({
    required String serviceId,
    required String status,
  }) async {
    final res = await _client.patch(
      '/api/vendor/services/$serviceId',
      body: {'status': status},
    );
    return marketplaceServiceFromBackendJson(res);
  }

  Future<void> upsertServiceAvailability({
    required String serviceId,
    required String availableDate,
    required bool isAvailable,
    String? notes,
  }) async {
    await _client.put(
      '/api/vendor/services/$serviceId/availability',
      body: {
        'available_date': availableDate,
        'is_available': isAvailable,
        if (notes != null && notes.trim().isNotEmpty) 'notes': notes.trim(),
      },
    );
  }

  Future<List<ServiceInquiryModel>> listVendorInquiries() async {
    final rows = await _client.getList('/api/vendor/inquiries');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(ServiceInquiryModel.fromJson)
        .toList();
  }

  Future<QuotationModel> submitQuotation({
    required String inquiryId,
    required List<Map<String, dynamic>> items,
    double additionalCharges = 0,
    double discountAmount = 0,
    required String validUntil,
    String? termsAndConditions,
  }) async {
    final res = await _client.post(
      '/api/vendor/inquiries/$inquiryId/quotations',
      body: {
        'items': items,
        'additional_charges': additionalCharges,
        'discount_amount': discountAmount,
        'valid_until': validUntil,
        if (termsAndConditions != null && termsAndConditions.trim().isNotEmpty)
          'terms_and_conditions': termsAndConditions.trim(),
      },
    );
    return QuotationModel.fromJson(res);
  }

  Future<List<BookingModel>> listVendorBookings() async {
    final rows = await _client.getList('/api/vendor/bookings');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(BookingModel.fromJson)
        .toList();
  }

  Future<BookingModel> updateVendorBookingStatus({
    required String bookingId,
    required String newStatus,
    String? reason,
  }) async {
    final res = await _client.patch(
      '/api/vendor/bookings/$bookingId/status',
      body: {
        'new_status': newStatus,
        if (reason != null && reason.trim().isNotEmpty) 'reason': reason.trim(),
      },
    );
    return BookingModel.fromJson(res);
  }

  Future<List<TransactionRecordModel>> listVendorTransactions() async {
    final rows = await _client.getList('/api/vendor/transactions');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(TransactionRecordModel.fromJson)
        .toList();
  }

  Future<List<PayoutRecordModel>> listVendorPayouts() async {
    final rows = await _client.getList('/api/vendor/payouts');
    return rows
        .whereType<Map<String, dynamic>>()
        .map(PayoutRecordModel.fromJson)
        .toList();
  }

  Future<VendorPayoutSummaryModel> getVendorPayoutSummary() async {
    final res = await _client.get('/api/vendor/payouts/summary');
    return VendorPayoutSummaryModel.fromJson(res);
  }
}

/// Live-backed [MarketplaceCatalogRepository] loaded from FastAPI `/api/marketplace/*`.
class LiveMarketplaceCatalogRepository implements MarketplaceCatalogRepository {
  LiveMarketplaceCatalogRepository({
    required this.categories,
    required this.services,
  });

  final List<MarketplaceCategory> categories;
  final List<MarketplaceService> services;

  @override
  List<MarketplaceCategory> getCategories() => categories;

  @override
  List<MarketplaceService> getAllServices() => services;

  @override
  List<MarketplaceService> getFeaturedServices() => services.take(4).toList();

  @override
  List<MarketplaceService> getPopularServices() => services.take(6).toList();

  @override
  MarketplaceService? getServiceById(String id) {
    for (final s in services) {
      if (s.id == id) return s;
    }
    return null;
  }

  @override
  List<MarketplaceService> getServicesForVendor(String vendorId) =>
      services.where((s) => s.vendorId == vendorId).toList();

  @override
  List<MarketplaceCategory> getRelatedCategories(String? anchorCategorySlug) {
    return categories
        .where((c) => c.slug != anchorCategorySlug)
        .take(4)
        .toList();
  }

  @override
  VendorPublicProfile? getVendorById(String id) {
    final matching = getServicesForVendor(id);
    if (matching.isEmpty) return null;
    final first = matching.first;
    return VendorPublicProfile(
      id: first.vendorId,
      businessName: first.vendorName,
      businessEntityType: 'Approved SME Partner',
      operatingAddress: first.serviceCoverage,
      serviceCoverage: first.serviceCoverage,
      yearsInOperation: 5,
      averageRating: first.averageRating,
      totalReviews: first.reviewCount,
      categoryNames: matching.map((s) => s.categoryName).toSet().toList(),
      portfolioHighlights: matching.map((s) => s.name).toList(),
      bio: 'Approved Handaan vendor delivering ${first.specialty}.',
      isSamplePreview: false,
    );
  }

  @override
  List<VendorPublicProfile> getSuggestedVendors({
    String? categorySlug,
    String? location,
  }) {
    final seen = <String>{};
    final out = <VendorPublicProfile>[];
    for (final srv in services) {
      if (categorySlug != null && srv.categorySlug != categorySlug) continue;
      if (location != null &&
          location.trim().isNotEmpty &&
          !srv.serviceCoverage.toLowerCase().contains(
            location.trim().toLowerCase(),
          )) {
        continue;
      }
      if (seen.add(srv.vendorId)) {
        final v = getVendorById(srv.vendorId);
        if (v != null) out.add(v);
      }
    }
    return out;
  }

  @override
  List<MarketplaceService> searchServices(MarketplaceSearchFilter filter) {
    final q = filter.query.trim().toLowerCase();
    final loc = filter.location?.trim().toLowerCase() ?? '';
    return services.where((s) {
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
      if (loc.isNotEmpty && !s.serviceCoverage.toLowerCase().contains(loc)) {
        return false;
      }
      if (q.isNotEmpty &&
          !s.name.toLowerCase().contains(q) &&
          !s.description.toLowerCase().contains(q) &&
          !s.specialty.toLowerCase().contains(q) &&
          !s.vendorName.toLowerCase().contains(q)) {
        return false;
      }
      return true;
    }).toList();
  }
}
