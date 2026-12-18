import 'package:flutter/material.dart';

import '../../marketplace/models/marketplace_models.dart';

double _toDouble(dynamic value, [double fallback = 0]) {
  if (value == null) return fallback;
  if (value is num) return value.toDouble();
  return double.tryParse(value.toString()) ?? fallback;
}

int _toInt(dynamic value, [int fallback = 0]) {
  if (value == null) return fallback;
  if (value is int) return value;
  if (value is num) return value.toInt();
  return int.tryParse(value.toString()) ?? fallback;
}

String _str(dynamic value, [String fallback = '']) =>
    value == null ? fallback : value.toString();

MarketplacePricingMethod _pricingMethodFromApi(String raw) {
  switch (raw) {
    case 'hourly':
      return MarketplacePricingMethod.hourly;
    case 'per_person':
      return MarketplacePricingMethod.perPerson;
    case 'per_event':
      return MarketplacePricingMethod.perEvent;
    case 'custom_quotation':
      return MarketplacePricingMethod.customQuotation;
    default:
      return MarketplacePricingMethod.fixed;
  }
}

IconData categoryIconForSlug(String slug) {
  switch (slug) {
    case 'venues':
      return Icons.villa_outlined;
    case 'catering':
      return Icons.restaurant_outlined;
    case 'photo-video':
      return Icons.camera_alt_outlined;
    case 'event-styling':
      return Icons.auto_awesome_outlined;
    case 'entertainment':
      return Icons.music_note_outlined;
    case 'production':
      return Icons.speaker_outlined;
    default:
      return Icons.celebration_outlined;
  }
}

MarketplaceCategory categoryFromBackendJson(Map<String, dynamic> json) {
  final slug = _str(json['slug']);
  return MarketplaceCategory(
    id: _str(json['id']),
    slug: slug,
    name: _str(json['name']),
    description: _str(json['description']),
    icon: categoryIconForSlug(slug),
  );
}

MarketplaceService marketplaceServiceFromBackendJson(
  Map<String, dynamic> json,
) {
  final packages = (json['packages'] as List? ?? const [])
      .whereType<Map<String, dynamic>>()
      .map(
        (pkg) => ServicePackageItem(
          id: _str(pkg['id']),
          packageName: _str(pkg['package_name']),
          description: _str(pkg['description']),
          pricePhp: _toDouble(pkg['price']),
          includedItems: (pkg['included_items'] as List? ?? const [])
              .map((e) => e.toString())
              .toList(),
          exclusions: (pkg['exclusions'] as List? ?? const [])
              .map((e) => e.toString())
              .toList(),
        ),
      )
      .toList();

  final pricingTiers = (json['pricing_tiers'] as List? ?? const [])
      .whereType<Map<String, dynamic>>()
      .toList();
  final firstTier = pricingTiers.isNotEmpty ? pricingTiers.first : null;

  final availabilities = (json['availabilities'] as List? ?? const [])
      .whereType<Map<String, dynamic>>()
      .where((slot) => slot['is_available'] == true)
      .map((slot) => _str(slot['available_date']))
      .toList();

  final coverage = _str(json['service_coverage'], 'Metro Manila');
  final pricingMethod = _pricingMethodFromApi(_str(json['pricing_method']));

  final firstImage = (json['images'] as List? ?? const [])
      .whereType<Map<String, dynamic>>()
      .firstOrNull;
  final rawImageUrl = (json['image_url'] ??
          json['primary_image_url'] ??
          firstImage?['storage_reference'])
      ?.toString()
      .trim();

  return MarketplaceService(
    id: _str(json['id']),
    vendorId: _str(json['vendor_id']),
    vendorName: _str(json['vendor_business_name'], 'Approved Vendor'),
    categorySlug: _str(json['category_slug'], 'general'),
    categoryName: _str(json['category_name'], 'Event Service'),
    name: _str(json['name']),
    description: _str(json['description']),
    specialty: _str(json['specialty']),
    startingPricePhp: _toDouble(json['starting_price']),
    pricingMethod: pricingMethod,
    serviceCoverage: coverage,
    city: coverage.split(',').first.trim(),
    province: coverage,
    region: 'Philippines',
    averageRating: _toDouble(json['vendor_rating']),
    reviewCount: _toInt(json['vendor_review_count']),
    packages: packages,
    availableDates: availabilities,
    showcaseHighlights: [
      _str(json['specialty']),
      if (json['additional_requirements'] != null)
        _str(json['additional_requirements']),
    ].where((e) => e.isNotEmpty).toList(),
    unitLabel: firstTier != null ? _str(firstTier['unit_label']) : null,
    minUnits: firstTier != null ? firstTier['min_units'] as int? : null,
    maxUnits: firstTier != null ? firstTier['max_units'] as int? : null,
    additionalRequirements: json['additional_requirements']?.toString(),
    imageUrl: (rawImageUrl != null && rawImageUrl.isNotEmpty) ? rawImageUrl : null,
    isFeatured: true,
    isPopular: _toInt(json['vendor_review_count']) > 0,
    isSamplePreview: false,
  );
}

class CustomerEventModel {
  const CustomerEventModel({
    required this.id,
    required this.eventType,
    required this.eventName,
    required this.eventDate,
    required this.expectedAttendees,
    required this.status,
    required this.locationSummary,
  });

  factory CustomerEventModel.fromJson(Map<String, dynamic> json) {
    return CustomerEventModel(
      id: _str(json['id']),
      eventType: _str(json['event_type']),
      eventName: _str(json['event_name']),
      eventDate: _str(json['event_date']),
      expectedAttendees: _toInt(json['expected_attendees'], 50),
      status: _str(json['status']),
      locationSummary: _str(json['location_summary']),
    );
  }

  final String id;
  final String eventType;
  final String eventName;
  final String eventDate;
  final int expectedAttendees;
  final String status;
  final String locationSummary;
}

class QuotationItemModel {
  const QuotationItemModel({
    required this.id,
    this.serviceId,
    required this.itemName,
    this.description,
    required this.quantity,
    required this.unitPrice,
    required this.lineTotal,
  });

  factory QuotationItemModel.fromJson(Map<String, dynamic> json) {
    return QuotationItemModel(
      id: _str(json['id']),
      serviceId: json['service_id']?.toString(),
      itemName: _str(json['item_name']),
      description: json['description']?.toString(),
      quantity: _toInt(json['quantity'], 1),
      unitPrice: _toDouble(json['unit_price']),
      lineTotal: _toDouble(json['line_total']),
    );
  }

  final String id;
  final String? serviceId;
  final String itemName;
  final String? description;
  final int quantity;
  final double unitPrice;
  final double lineTotal;
}

class QuotationModel {
  const QuotationModel({
    required this.id,
    required this.inquiryId,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.quotationReference,
    required this.subtotalAmount,
    required this.additionalCharges,
    required this.discountAmount,
    required this.totalAmount,
    required this.currency,
    required this.validUntil,
    this.termsAndConditions,
    required this.status,
    this.bookingId,
    required this.items,
  });

  factory QuotationModel.fromJson(Map<String, dynamic> json) {
    return QuotationModel(
      id: _str(json['id']),
      inquiryId: _str(json['inquiry_id']),
      vendorId: _str(json['vendor_id']),
      vendorBusinessName: _str(json['vendor_business_name']),
      quotationReference: _str(json['quotation_reference']),
      subtotalAmount: _toDouble(json['subtotal_amount']),
      additionalCharges: _toDouble(json['additional_charges']),
      discountAmount: _toDouble(json['discount_amount']),
      totalAmount: _toDouble(json['total_amount']),
      currency: _str(json['currency'], 'PHP'),
      validUntil: _str(json['valid_until']),
      termsAndConditions: json['terms_and_conditions']?.toString(),
      status: _str(json['status']),
      bookingId: json['booking_id']?.toString(),
      items: (json['items'] as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(QuotationItemModel.fromJson)
          .toList(),
    );
  }

  final String id;
  final String inquiryId;
  final String vendorId;
  final String vendorBusinessName;
  final String quotationReference;
  final double subtotalAmount;
  final double additionalCharges;
  final double discountAmount;
  final double totalAmount;
  final String currency;
  final String validUntil;
  final String? termsAndConditions;
  final String status;
  final String? bookingId;
  final List<QuotationItemModel> items;

  bool get isAcceptable => status == 'sent' || status == 'revised';
}

class InquiryServiceItemModel {
  const InquiryServiceItemModel({
    required this.id,
    this.serviceId,
    this.serviceName,
    required this.serviceCategoryName,
    this.notes,
  });

  factory InquiryServiceItemModel.fromJson(Map<String, dynamic> json) {
    return InquiryServiceItemModel(
      id: _str(json['id']),
      serviceId: json['service_id']?.toString(),
      serviceName: json['service_name']?.toString(),
      serviceCategoryName: _str(json['service_category_name']),
      notes: json['notes']?.toString(),
    );
  }

  final String id;
  final String? serviceId;
  final String? serviceName;
  final String serviceCategoryName;
  final String? notes;
}

class ServiceInquiryModel {
  const ServiceInquiryModel({
    required this.id,
    required this.customerId,
    required this.customerName,
    this.eventId,
    this.eventName,
    required this.eventType,
    required this.requestedCategories,
    required this.eventDate,
    required this.eventLocationSummary,
    this.budgetAmount,
    required this.description,
    required this.status,
    this.submittedAt,
    required this.requestedServices,
    required this.quotations,
  });

  factory ServiceInquiryModel.fromJson(Map<String, dynamic> json) {
    return ServiceInquiryModel(
      id: _str(json['id']),
      customerId: _str(json['customer_id']),
      customerName: _str(json['customer_name']),
      eventId: json['event_id']?.toString(),
      eventName: json['event_name']?.toString(),
      eventType: _str(json['event_type']),
      requestedCategories: (json['requested_categories'] as List? ?? const [])
          .map((e) => e.toString())
          .toList(),
      eventDate: _str(json['event_date']),
      eventLocationSummary: _str(json['event_location_summary']),
      budgetAmount: json['budget_amount'] != null
          ? _toDouble(json['budget_amount'])
          : null,
      description: _str(json['description']),
      status: _str(json['status']),
      submittedAt: json['submitted_at']?.toString(),
      requestedServices: (json['requested_services'] as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(InquiryServiceItemModel.fromJson)
          .toList(),
      quotations: (json['quotations'] as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(QuotationModel.fromJson)
          .toList(),
    );
  }

  final String id;
  final String customerId;
  final String customerName;
  final String? eventId;
  final String? eventName;
  final String eventType;
  final List<String> requestedCategories;
  final String eventDate;
  final String eventLocationSummary;
  final double? budgetAmount;
  final String description;
  final String status;
  final String? submittedAt;
  final List<InquiryServiceItemModel> requestedServices;
  final List<QuotationModel> quotations;
}

class BookingStatusHistoryModel {
  const BookingStatusHistoryModel({
    required this.id,
    this.previousStatus,
    required this.newStatus,
    this.reason,
    required this.changedAt,
  });

  factory BookingStatusHistoryModel.fromJson(Map<String, dynamic> json) {
    return BookingStatusHistoryModel(
      id: _str(json['id']),
      previousStatus: json['previous_status']?.toString(),
      newStatus: _str(json['new_status']),
      reason: json['reason']?.toString(),
      changedAt: _str(json['changed_at']),
    );
  }

  final String id;
  final String? previousStatus;
  final String newStatus;
  final String? reason;
  final String changedAt;
}

class BookingModel {
  const BookingModel({
    required this.id,
    required this.bookingReference,
    required this.bookingType,
    required this.customerId,
    required this.customerName,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.serviceId,
    required this.serviceName,
    this.servicePackageId,
    this.servicePackageName,
    required this.eventId,
    required this.eventName,
    this.acceptedQuotationId,
    this.quotationReference,
    required this.bookedAt,
    required this.serviceDate,
    required this.agreedAmount,
    required this.currency,
    required this.paymentStatus,
    required this.bookingStatus,
    this.cancellationReason,
    this.latestPaymentId,
    this.latestPaymentUrl,
    required this.statusHistory,
  });

  factory BookingModel.fromJson(Map<String, dynamic> json) {
    return BookingModel(
      id: _str(json['id']),
      bookingReference: _str(json['booking_reference']),
      bookingType: _str(json['booking_type']),
      customerId: _str(json['customer_id']),
      customerName: _str(json['customer_name']),
      vendorId: _str(json['vendor_id']),
      vendorBusinessName: _str(json['vendor_business_name']),
      serviceId: _str(json['service_id']),
      serviceName: _str(json['service_name']),
      servicePackageId: json['service_package_id']?.toString(),
      servicePackageName: json['service_package_name']?.toString(),
      eventId: _str(json['event_id']),
      eventName: _str(json['event_name']),
      acceptedQuotationId: json['accepted_quotation_id']?.toString(),
      quotationReference: json['quotation_reference']?.toString(),
      bookedAt: _str(json['booked_at']),
      serviceDate: _str(json['service_date']),
      agreedAmount: _toDouble(json['agreed_amount']),
      currency: _str(json['currency'], 'PHP'),
      paymentStatus: _str(json['payment_status']),
      bookingStatus: _str(json['booking_status']),
      cancellationReason: json['cancellation_reason']?.toString(),
      latestPaymentId: json['latest_payment_id']?.toString(),
      latestPaymentUrl: json['latest_payment_url']?.toString(),
      statusHistory: (json['status_history'] as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(BookingStatusHistoryModel.fromJson)
          .toList(),
    );
  }

  final String id;
  final String bookingReference;
  final String bookingType;
  final String customerId;
  final String customerName;
  final String vendorId;
  final String vendorBusinessName;
  final String serviceId;
  final String serviceName;
  final String? servicePackageId;
  final String? servicePackageName;
  final String eventId;
  final String eventName;
  final String? acceptedQuotationId;
  final String? quotationReference;
  final String bookedAt;
  final String serviceDate;
  final double agreedAmount;
  final String currency;
  final String paymentStatus;
  final String bookingStatus;
  final String? cancellationReason;
  final String? latestPaymentId;
  final String? latestPaymentUrl;
  final List<BookingStatusHistoryModel> statusHistory;

  bool get canInitiatePayment =>
      paymentStatus != 'paid' &&
      paymentStatus != 'refunded' &&
      paymentStatus != 'cancelled' &&
      bookingStatus != 'cancelled' &&
      (bookingStatus == 'awaiting_payment' ||
          bookingStatus == 'pending_confirmation');

  bool get canRequestRefund =>
      paymentStatus == 'paid' &&
      bookingStatus != 'cancelled' &&
      bookingStatus != 'completed';
}

class PaymentSessionModel {
  const PaymentSessionModel({
    required this.paymentId,
    required this.transactionId,
    required this.bookingId,
    required this.paymentReference,
    required this.gatewayName,
    this.gatewayTransactionReference,
    this.checkoutUrl,
    required this.amount,
    required this.currency,
    required this.status,
    required this.platformFeeRatePercent,
    required this.platformFeeAmount,
    required this.vendorPayableAmount,
    this.paidAt,
  });

  factory PaymentSessionModel.fromJson(Map<String, dynamic> json) {
    return PaymentSessionModel(
      paymentId: _str(json['payment_id']),
      transactionId: _str(json['transaction_id']),
      bookingId: _str(json['booking_id']),
      paymentReference: _str(json['payment_reference']),
      gatewayName: _str(json['gateway_name']),
      gatewayTransactionReference: json['gateway_transaction_reference']
          ?.toString(),
      checkoutUrl: json['checkout_url']?.toString(),
      amount: _toDouble(json['amount']),
      currency: _str(json['currency'], 'PHP'),
      status: _str(json['status']),
      platformFeeRatePercent: _toDouble(json['platform_fee_rate_percent']),
      platformFeeAmount: _toDouble(json['platform_fee_amount']),
      vendorPayableAmount: _toDouble(json['vendor_payable_amount']),
      paidAt: json['paid_at']?.toString(),
    );
  }

  final String paymentId;
  final String transactionId;
  final String bookingId;
  final String paymentReference;
  final String gatewayName;
  final String? gatewayTransactionReference;
  final String? checkoutUrl;
  final double amount;
  final String currency;
  final String status;
  final double platformFeeRatePercent;
  final double platformFeeAmount;
  final double vendorPayableAmount;
  final String? paidAt;
}

class TransactionRecordModel {
  const TransactionRecordModel({
    required this.id,
    required this.transactionReference,
    required this.bookingId,
    required this.bookingReference,
    required this.bookingType,
    required this.serviceName,
    required this.customerId,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.transactionType,
    required this.grossAmount,
    required this.platformFeeRatePercent,
    required this.platformFeeAmount,
    this.gatewayFeeAmount,
    required this.vendorPayableAmount,
    required this.currency,
    required this.paymentStatus,
    this.latestPaymentId,
    this.latestPaymentReference,
    this.latestCheckoutUrl,
    this.payoutStatus,
    required this.createdAt,
  });

  factory TransactionRecordModel.fromJson(Map<String, dynamic> json) {
    return TransactionRecordModel(
      id: _str(json['id']),
      transactionReference: _str(json['transaction_reference']),
      bookingId: _str(json['booking_id']),
      bookingReference: _str(json['booking_reference']),
      bookingType: _str(json['booking_type']),
      serviceName: _str(json['service_name']),
      customerId: _str(json['customer_id']),
      vendorId: _str(json['vendor_id']),
      vendorBusinessName: _str(json['vendor_business_name']),
      transactionType: _str(json['transaction_type']),
      grossAmount: _toDouble(json['gross_amount']),
      platformFeeRatePercent: _toDouble(json['platform_fee_rate_percent']),
      platformFeeAmount: _toDouble(json['platform_fee_amount']),
      gatewayFeeAmount: json['gateway_fee_amount'] != null
          ? _toDouble(json['gateway_fee_amount'])
          : null,
      vendorPayableAmount: _toDouble(json['vendor_payable_amount']),
      currency: _str(json['currency'], 'PHP'),
      paymentStatus: _str(json['payment_status']),
      latestPaymentId: json['latest_payment_id']?.toString(),
      latestPaymentReference: json['latest_payment_reference']?.toString(),
      latestCheckoutUrl: json['latest_checkout_url']?.toString(),
      payoutStatus: json['payout_status']?.toString(),
      createdAt: _str(json['created_at']),
    );
  }

  final String id;
  final String transactionReference;
  final String bookingId;
  final String bookingReference;
  final String bookingType;
  final String serviceName;
  final String customerId;
  final String vendorId;
  final String vendorBusinessName;
  final String transactionType;
  final double grossAmount;
  final double platformFeeRatePercent;
  final double platformFeeAmount;
  final double? gatewayFeeAmount;
  final double vendorPayableAmount;
  final String currency;
  final String paymentStatus;
  final String? latestPaymentId;
  final String? latestPaymentReference;
  final String? latestCheckoutUrl;
  final String? payoutStatus;
  final String createdAt;
}

class PayoutRecordModel {
  const PayoutRecordModel({
    required this.id,
    required this.vendorId,
    required this.transactionId,
    required this.transactionReference,
    this.bookingReference,
    required this.payoutReference,
    this.gatewayPayoutReference,
    required this.amount,
    required this.currency,
    required this.status,
    this.adminNotes,
    this.disbursedAt,
    required this.createdAt,
  });

  factory PayoutRecordModel.fromJson(Map<String, dynamic> json) {
    return PayoutRecordModel(
      id: _str(json['id']),
      vendorId: _str(json['vendor_id']),
      transactionId: _str(json['transaction_id']),
      transactionReference: _str(json['transaction_reference']),
      bookingReference: json['booking_reference']?.toString(),
      payoutReference: _str(json['payout_reference']),
      gatewayPayoutReference: json['gateway_payout_reference']?.toString(),
      amount: _toDouble(json['amount']),
      currency: _str(json['currency'], 'PHP'),
      status: _str(json['status']),
      adminNotes: json['admin_notes']?.toString(),
      disbursedAt: json['disbursed_at']?.toString(),
      createdAt: _str(json['created_at']),
    );
  }

  final String id;
  final String vendorId;
  final String transactionId;
  final String transactionReference;
  final String? bookingReference;
  final String payoutReference;
  final String? gatewayPayoutReference;
  final double amount;
  final String currency;
  final String status;
  final String? adminNotes;
  final String? disbursedAt;
  final String createdAt;
}

class VendorPayoutSummaryModel {
  const VendorPayoutSummaryModel({
    required this.vendorId,
    required this.currency,
    required this.totalGrossEarnings,
    required this.totalPlatformCommission,
    required this.totalNetEarnings,
    required this.pendingPayoutAmount,
    required this.scheduledPayoutAmount,
    required this.completedPayoutAmount,
    required this.cancelledPayoutAmount,
    required this.payoutCount,
  });

  factory VendorPayoutSummaryModel.fromJson(Map<String, dynamic> json) {
    return VendorPayoutSummaryModel(
      vendorId: _str(json['vendor_id']),
      currency: _str(json['currency'], 'PHP'),
      totalGrossEarnings: _toDouble(json['total_gross_earnings']),
      totalPlatformCommission: _toDouble(json['total_platform_commission']),
      totalNetEarnings: _toDouble(json['total_net_earnings']),
      pendingPayoutAmount: _toDouble(json['pending_payout_amount']),
      scheduledPayoutAmount: _toDouble(json['scheduled_payout_amount']),
      completedPayoutAmount: _toDouble(json['completed_payout_amount']),
      cancelledPayoutAmount: _toDouble(json['cancelled_payout_amount']),
      payoutCount: _toInt(json['payout_count']),
    );
  }

  final String vendorId;
  final String currency;
  final double totalGrossEarnings;
  final double totalPlatformCommission;
  final double totalNetEarnings;
  final double pendingPayoutAmount;
  final double scheduledPayoutAmount;
  final double completedPayoutAmount;
  final double cancelledPayoutAmount;
  final int payoutCount;
}

class MaskedPayoutAccountModel {
  const MaskedPayoutAccountModel({
    required this.payoutMethod,
    this.maskedAccountNumber,
    required this.verificationStatus,
  });

  factory MaskedPayoutAccountModel.fromJson(Map<String, dynamic> json) {
    return MaskedPayoutAccountModel(
      payoutMethod: _str(json['payout_method']),
      maskedAccountNumber: json['masked_account_number']?.toString(),
      verificationStatus: _str(json['verification_status']),
    );
  }

  final String payoutMethod;
  final String? maskedAccountNumber;
  final String verificationStatus;
}

class VendorDashboardSummaryModel {
  const VendorDashboardSummaryModel({
    required this.vendorId,
    required this.businessName,
    required this.serviceCoverage,
    required this.averageRating,
    required this.totalReviews,
    required this.activeServicesCount,
    required this.totalServicesCount,
    required this.openInquiriesCount,
    required this.activeBookingsCount,
    required this.completedBookingsCount,
    required this.settledGrossAmount,
    required this.pendingPayoutAmount,
    required this.platformFeeRatePercent,
    required this.payoutAccounts,
  });

  factory VendorDashboardSummaryModel.fromJson(Map<String, dynamic> json) {
    return VendorDashboardSummaryModel(
      vendorId: _str(json['vendor_id']),
      businessName: _str(json['business_name']),
      serviceCoverage: _str(json['service_coverage']),
      averageRating: _toDouble(json['average_rating']),
      totalReviews: _toInt(json['total_reviews']),
      activeServicesCount: _toInt(json['active_services_count']),
      totalServicesCount: _toInt(json['total_services_count']),
      openInquiriesCount: _toInt(json['open_inquiries_count']),
      activeBookingsCount: _toInt(json['active_bookings_count']),
      completedBookingsCount: _toInt(json['completed_bookings_count']),
      settledGrossAmount: _toDouble(json['settled_gross_amount']),
      pendingPayoutAmount: _toDouble(json['pending_payout_amount']),
      platformFeeRatePercent: _toDouble(json['platform_fee_rate_percent'], 10.0),
      payoutAccounts: (json['payout_accounts'] as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(MaskedPayoutAccountModel.fromJson)
          .toList(),
    );
  }

  final String vendorId;
  final String businessName;
  final String serviceCoverage;
  final double averageRating;
  final int totalReviews;
  final int activeServicesCount;
  final int totalServicesCount;
  final int openInquiriesCount;
  final int activeBookingsCount;
  final int completedBookingsCount;
  final double settledGrossAmount;
  final double pendingPayoutAmount;
  final double platformFeeRatePercent;
  final List<MaskedPayoutAccountModel> payoutAccounts;
}

class RefundRecordModel {
  const RefundRecordModel({
    required this.id,
    required this.refundReference,
    required this.bookingId,
    required this.bookingReference,
    required this.serviceName,
    required this.paymentId,
    required this.transactionId,
    required this.amount,
    required this.currency,
    required this.reason,
    required this.status,
    this.gatewayRefundReference,
    this.decisionReason,
    this.failureReason,
    this.processedAt,
    this.createdAt,
  });

  factory RefundRecordModel.fromJson(Map<String, dynamic> json) {
    return RefundRecordModel(
      id: _str(json['id']),
      refundReference: _str(json['refund_reference']),
      bookingId: _str(json['booking_id']),
      bookingReference: _str(json['booking_reference']),
      serviceName: _str(json['service_name']),
      paymentId: _str(json['payment_id']),
      transactionId: _str(json['transaction_id']),
      amount: _toDouble(json['amount']),
      currency: _str(json['currency'], 'PHP'),
      reason: _str(json['reason']),
      status: _str(json['status']),
      gatewayRefundReference: json['gateway_refund_reference']?.toString(),
      decisionReason: json['decision_reason']?.toString(),
      failureReason: json['failure_reason']?.toString(),
      processedAt: json['processed_at']?.toString(),
      createdAt: json['created_at']?.toString(),
    );
  }

  final String id;
  final String refundReference;
  final String bookingId;
  final String bookingReference;
  final String serviceName;
  final String paymentId;
  final String transactionId;
  final double amount;
  final String currency;
  final String reason;
  final String status;
  final String? gatewayRefundReference;
  final String? decisionReason;
  final String? failureReason;
  final String? processedAt;
  final String? createdAt;
}
