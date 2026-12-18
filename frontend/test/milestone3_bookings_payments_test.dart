import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/preview/marketplace_catalog_repository.dart';
import 'package:frontend/core/services/handaan_api_client.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/bookings_payments/models/milestone3_models.dart';
import 'package:frontend/features/bookings_payments/screens/customer_bookings_screen.dart';
import 'package:frontend/features/bookings_payments/screens/customer_inquiries_screen.dart';
import 'package:frontend/features/bookings_payments/screens/transactions_history_screen.dart';
import 'package:frontend/features/bookings_payments/screens/vendor_payouts_screen.dart';
import 'package:frontend/features/bookings_payments/services/milestone3_api_service.dart';
import 'package:frontend/features/marketplace/models/marketplace_models.dart';
import 'package:frontend/features/marketplace/screens/service_detail_screen.dart';
import 'package:frontend/features/vendor_application/screens/vendor_dashboard_screen.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

class _FakeMilestone3ApiService extends Milestone3ApiService {
  _FakeMilestone3ApiService()
    : super(
        client: HandaanApiClient(
          httpClient: MockClient((_) async => http.Response('{}', 200)),
          baseUrl: 'http://127.0.0.1:8000',
        ),
      );

  @override
  Future<List<ServiceInquiryModel>> listCustomerInquiries() async {
    return [
      ServiceInquiryModel.fromJson({
        'id': 'inq-1',
        'customer_id': 'cust-1',
        'customer_name': 'Verified Customer',
        'event_id': 'ev-1',
        'event_name': 'Wedding Reception',
        'event_type': 'wedding',
        'requested_categories': ['Catering'],
        'event_date': '2027-09-12',
        'event_location_summary': 'Tagaytay City',
        'budget_amount': 90000,
        'description': 'Full banquet catering for 120 guests.',
        'status': 'quoted',
        'requested_services': [],
        'quotations': [
          {
            'id': 'qt-1',
            'inquiry_id': 'inq-1',
            'vendor_id': 'ven-1',
            'vendor_business_name': 'Narra Events Estate',
            'quotation_reference': 'QT-2027-0912',
            'subtotal_amount': 85000,
            'additional_charges': 5000,
            'discount_amount': 0,
            'total_amount': 90000,
            'currency': 'PHP',
            'valid_until': '2027-08-30',
            'terms_and_conditions': 'Settlement via Xendit sandbox.',
            'status': 'sent',
            'items': [
              {
                'id': 'qi-1',
                'item_name': 'Grand Banquet Spread',
                'quantity': 1,
                'unit_price': 85000,
                'line_total': 85000,
              },
            ],
          },
        ],
      }),
    ];
  }

  @override
  Future<List<BookingModel>> listCustomerBookings() async {
    return [
      BookingModel.fromJson({
        'id': 'bk-1',
        'booking_reference': 'BK-2027-DIRECT1',
        'booking_type': 'direct',
        'customer_id': 'cust-1',
        'customer_name': 'Verified Customer',
        'vendor_id': 'ven-1',
        'vendor_business_name': 'Narra Events Estate',
        'service_id': 'srv-1',
        'service_name': 'Grand Narra Pavilion',
        'event_id': 'ev-1',
        'event_name': 'Garden Rites',
        'booked_at': '2026-12-09T00:00:00Z',
        'service_date': '2027-09-12',
        'agreed_amount': 85000,
        'currency': 'PHP',
        'payment_status': 'pending',
        'booking_status': 'awaiting_payment',
        'status_history': [],
      }),
    ];
  }

  @override
  Future<List<TransactionRecordModel>> listCustomerTransactions() async {
    return [
      TransactionRecordModel.fromJson({
        'id': 'tx-1',
        'transaction_reference': 'TXN-2027-0001',
        'booking_id': 'bk-1',
        'booking_reference': 'BK-2027-DIRECT1',
        'booking_type': 'direct',
        'service_name': 'Grand Narra Pavilion',
        'customer_id': 'cust-1',
        'vendor_id': 'ven-1',
        'vendor_business_name': 'Narra Events Estate',
        'transaction_type': 'booking_payment',
        'gross_amount': 85000,
        'platform_fee_rate_percent': 10.0,
        'platform_fee_amount': 8500,
        'gateway_fee_amount': 125,
        'vendor_payable_amount': 76500,
        'currency': 'PHP',
        'payment_status': 'paid',
        'payout_status': 'pending',
        'created_at': '2026-12-09T00:00:00Z',
      }),
    ];
  }

  @override
  Future<VendorDashboardSummaryModel> fetchVendorDashboard() async {
    return VendorDashboardSummaryModel.fromJson({
      'vendor_id': 'ven-1',
      'business_name': 'Narra Events Estate',
      'service_coverage': 'Metro Manila & Tagaytay',
      'average_rating': 4.9,
      'total_reviews': 24,
      'active_services_count': 5,
      'total_services_count': 5,
      'open_inquiries_count': 2,
      'active_bookings_count': 3,
      'completed_bookings_count': 1,
      'settled_gross_amount': 205000,
      'pending_payout_amount': 76500,
      'platform_fee_rate_percent': 10.0,
      'payout_accounts': [
        {
          'payout_method': 'BPI Corporate',
          'masked_account_number': '****4321',
          'verification_status': 'approved',
        },
      ],
    });
  }

  @override
  Future<List<PayoutRecordModel>> listVendorPayouts() async {
    return [
      PayoutRecordModel.fromJson({
        'id': 'pout-1',
        'vendor_id': 'ven-1',
        'transaction_id': 'tx-1',
        'transaction_reference': 'TXN-2027-0001',
        'payout_reference': 'POUT-2027-0001',
        'amount': 76500,
        'currency': 'PHP',
        'status': 'pending',
        'disbursed_at': null,
        'created_at': '2026-12-09T00:00:00Z',
      }),
    ];
  }
}

void main() {
  group('Milestone 3 Models & Live Catalog Mapper', () {
    test('maps FastAPI service JSON into live MarketplaceService', () {
      final raw = jsonDecode('''
      {
        "id": "srv-uuid-1",
        "vendor_id": "ven-uuid-1",
        "category_id": "cat-uuid-1",
        "category_name": "Venues",
        "category_slug": "venues",
        "vendor_business_name": "Narra Estate",
        "vendor_rating": "4.85",
        "vendor_review_count": 12,
        "name": "Grand Narra Pavilion",
        "description": "Glass ridge pavilion",
        "specialty": "Weddings",
        "starting_price": "85000.00",
        "pricing_method": "per_event",
        "status": "active",
        "service_coverage": "Tagaytay City, Cavite",
        "packages": [],
        "pricing_tiers": [],
        "availabilities": [
          {"id": "a1", "service_id": "srv-uuid-1", "available_date": "2027-09-12", "is_available": true}
        ],
        "images": []
      }
      ''') as Map<String, dynamic>;

      final service = marketplaceServiceFromBackendJson(raw);
      expect(service.id, 'srv-uuid-1');
      expect(service.isSamplePreview, isFalse);
      expect(service.pricingMethod, MarketplacePricingMethod.perEvent);
      expect(service.startingPricePhp, 85000.0);
      expect(service.availableDates, ['2027-09-12']);

      final repo = LiveMarketplaceCatalogRepository(
        categories: [
          const MarketplaceCategory(
            id: 'cat-uuid-1',
            slug: 'venues',
            name: 'Venues',
            description: 'Event venues',
            icon: Icons.villa_outlined,
          ),
        ],
        services: [service],
      );
      expect(
        repo
            .searchServices(const MarketplaceSearchFilter(query: 'Pavilion'))
            .length,
        1,
      );
    });
  });

  group('Milestone 3 Customer & Vendor UI Screens', () {
    final fakeApi = _FakeMilestone3ApiService();

    testWidgets(
      'ServiceDetailScreen opens Direct Booking sheet for live services and disables Direct Book on custom_quotation',
      (WidgetTester tester) async {
        final liveFixed = MarketplaceService(
          id: 'srv-uuid-1',
          vendorId: 'ven-1',
          vendorName: 'Narra Estate',
          categorySlug: 'venues',
          categoryName: 'Venues',
          name: 'Grand Narra Pavilion',
          description: 'Pavilion rental',
          specialty: 'Weddings',
          startingPricePhp: 85000,
          pricingMethod: MarketplacePricingMethod.perEvent,
          serviceCoverage: 'Tagaytay City',
          city: 'Tagaytay City',
          province: 'Cavite',
          region: 'CALABARZON',
          averageRating: 4.9,
          reviewCount: 10,
          packages: const [],
          availableDates: const ['2027-09-12'],
          showcaseHighlights: const ['Glass Pavilion'],
          isSamplePreview: false,
        );

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: ServiceDetailScreen(
              service: liveFixed,
              isAuthenticatedOverride: true,
              isVerifiedOverride: true,
              isAdminOverride: false,
            ),
          ),
        );
        await tester.pumpAndSettle();

        await tester.ensureVisible(find.text('Direct Book'));
        await tester.tap(find.text('Direct Book'));
        await tester.pumpAndSettle();

        expect(
          find.text('Direct Booking — Grand Narra Pavilion'),
          findsOneWidget,
        );
        expect(find.text('₱85,000'), findsAtLeastNWidgets(1));

        // Verify custom_quotation service disables Direct Book ('Quote Only').
        final quoteOnly = MarketplaceService(
          id: 'srv-uuid-2',
          vendorId: 'ven-1',
          vendorName: 'Narra Estate',
          categorySlug: 'event-styling',
          categoryName: 'Event Styling',
          name: 'Bespoke Stage Styling',
          description: 'Custom quote styling',
          specialty: 'Styling',
          startingPricePhp: 50000,
          pricingMethod: MarketplacePricingMethod.customQuotation,
          serviceCoverage: 'Metro Manila',
          city: 'Manila',
          province: 'Metro Manila',
          region: 'NCR',
          averageRating: 4.8,
          reviewCount: 4,
          packages: const [],
          availableDates: const [],
          showcaseHighlights: const [],
          isSamplePreview: false,
        );
        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: ServiceDetailScreen(
              service: quoteOnly,
              isAuthenticatedOverride: true,
              isVerifiedOverride: true,
              isAdminOverride: false,
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('Quote Only'), findsOneWidget);
      },
    );

    testWidgets(
      'CustomerInquiriesScreen, CustomerBookingsScreen, and TransactionsHistoryScreen display live workflows cleanly',
      (WidgetTester tester) async {
        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: CustomerInquiriesScreen(apiService: fakeApi),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('QT-2027-0912 • Narra Events Estate'), findsOneWidget);
        expect(find.text('Accept & Book'), findsOneWidget);

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: CustomerBookingsScreen(apiService: fakeApi),
          ),
        );
        await tester.pumpAndSettle();
        expect(
          find.text('BK-2027-DIRECT1 • Grand Narra Pavilion'),
          findsOneWidget,
        );
        expect(find.text('DIRECT'), findsOneWidget);
        expect(find.text('Pay via Xendit'), findsOneWidget);

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: TransactionsHistoryScreen(apiService: fakeApi),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('TXN-2027-0001'), findsOneWidget);
        expect(
          find.textContaining('Platform Commission (10.00%): ₱8,500'),
          findsOneWidget,
        );
        expect(
          find.textContaining('Payment Gateway Fee (Separate): ₱125'),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      'VendorDashboardScreen and VendorPayoutsScreen show KPIs and masked payout accounts without PII leakage',
      (WidgetTester tester) async {
        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: VendorDashboardScreen(apiService: fakeApi),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.text('Narra Events Estate'), findsOneWidget);
        expect(find.text('Fee Rate (Provisional)'), findsOneWidget);
        expect(find.text('10.00%'), findsOneWidget);
        expect(find.textContaining('****4321'), findsOneWidget);

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: VendorPayoutsScreen(apiService: fakeApi),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.text('POUT-2027-0001 • ₱76,500'), findsOneWidget);
        expect(
          find.textContaining('Pending remittance policy disbursement'),
          findsOneWidget,
        );
      },
    );
  });
}
