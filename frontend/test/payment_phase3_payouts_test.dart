import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/bookings_payments/models/milestone3_models.dart';
import 'package:frontend/features/bookings_payments/screens/vendor_payouts_screen.dart';
import 'package:frontend/features/bookings_payments/services/milestone3_api_service.dart';
import 'package:frontend/features/super_admin/models/super_admin_ops_models.dart';
import 'package:frontend/features/super_admin/screens/super_admin_transactions_screen.dart';
import 'package:frontend/features/super_admin/services/super_admin_ops_api_service.dart';

class _FakeVendorPayoutApi extends Milestone3ApiService {
  _FakeVendorPayoutApi({this.shouldFail = false}) : super();

  final bool shouldFail;
  List<PayoutRecordModel> payouts = const [];
  VendorPayoutSummaryModel? summary;

  @override
  Future<List<PayoutRecordModel>> listVendorPayouts() async {
    if (shouldFail) throw Exception('Network timeout');
    return payouts;
  }

  @override
  Future<VendorPayoutSummaryModel> getVendorPayoutSummary() async {
    if (shouldFail) throw Exception('Network timeout');
    return summary ??
        const VendorPayoutSummaryModel(
          vendorId: 'ven-1',
          currency: 'PHP',
          totalGrossEarnings: 0,
          totalPlatformCommission: 0,
          totalNetEarnings: 0,
          pendingPayoutAmount: 0,
          scheduledPayoutAmount: 0,
          completedPayoutAmount: 0,
          cancelledPayoutAmount: 0,
          payoutCount: 0,
        );
  }
}

class _FakeSuperAdminPayoutApi extends SuperAdminOpsApiService {
  _FakeSuperAdminPayoutApi() : super();

  String? completedPayoutId;
  String? completedRef;
  String? completedNotes;
  bool? completedConfirmed;

  @override
  Future<SuperAdminTransactionPage> listTransactions({
    int page = 1,
    int pageSize = 20,
    String? paymentStatus,
    String? search,
  }) async => const SuperAdminTransactionPage(
    items: [],
    total: 0,
    page: 1,
    pageSize: 20,
    totalSettledGross: 0,
    totalPlatformCommission: 0,
  );

  @override
  Future<SuperAdminPayoutPage> listPayouts({
    int page = 1,
    int pageSize = 20,
    String? payoutStatus,
    String? vendorId,
  }) async => SuperAdminPayoutPage.fromJson({
    'items': [
      {
        'id': 'po-1',
        'payoutReference': 'PO-001',
        'transactionId': 'tx-1',
        'transactionReference': 'TX-001',
        'bookingReference': 'BK-001',
        'vendorId': 'ven-1',
        'vendorBusinessName': 'Davao Feast Catering',
        'payoutMethodLabel': 'GCash',
        'grossAmount': '20000.00',
        'platformFeeAmount': '2000.00',
        'amount': '18000.00',
        'currency': 'PHP',
        'status': 'pending',
      },
    ],
    'total': 1,
    'page': 1,
    'pageSize': 20,
    'totalPendingAmount': '18000.00',
    'totalPaidAmount': '0.00',
  });

  @override
  Future<SuperAdminRefundPage> listRefunds({
    int page = 1,
    int pageSize = 20,
    String? refundStatus,
  }) async => const SuperAdminRefundPage(
    items: [],
    total: 0,
    page: 1,
    pageSize: 20,
    pendingCount: 0,
  );

  @override
  Future<SuperAdminPayoutItem> completeManualPayout(
    String payoutId, {
    required String payoutReference,
    required DateTime disbursedAt,
    required String adminNotes,
    required bool confirmed,
  }) async {
    completedPayoutId = payoutId;
    completedRef = payoutReference;
    completedNotes = adminNotes;
    completedConfirmed = confirmed;
    return SuperAdminPayoutItem.fromJson({
      'id': payoutId,
      'payoutReference': 'PO-001',
      'transactionId': 'tx-1',
      'transactionReference': 'TX-001',
      'bookingReference': 'BK-001',
      'vendorId': 'ven-1',
      'vendorBusinessName': 'Davao Feast Catering',
      'payoutMethodLabel': 'GCash',
      'grossAmount': '20000.00',
      'platformFeeAmount': '2000.00',
      'amount': '18000.00',
      'currency': 'PHP',
      'status': 'paid',
      'gatewayPayoutReference': payoutReference,
      'adminNotes': adminNotes,
      'disbursedAt': disbursedAt.toIso8601String(),
    });
  }
}

void main() {
  testWidgets(
    'VendorPayoutsScreen displays backend earnings summary and payout history',
    (tester) async {
      final api = _FakeVendorPayoutApi()
        ..summary = const VendorPayoutSummaryModel(
          vendorId: 'ven-1',
          currency: 'PHP',
          totalGrossEarnings: 20000,
          totalPlatformCommission: 2000,
          totalNetEarnings: 18000,
          pendingPayoutAmount: 18000,
          scheduledPayoutAmount: 0,
          completedPayoutAmount: 0,
          cancelledPayoutAmount: 0,
          payoutCount: 1,
        )
        ..payouts = [
          PayoutRecordModel.fromJson({
            'id': 'po-1',
            'vendor_id': 'ven-1',
            'transaction_id': 'tx-1',
            'transaction_reference': 'TX-001',
            'booking_reference': 'BK-001',
            'payout_reference': 'PO-001',
            'amount': 18000.0,
            'currency': 'PHP',
            'status': 'pending',
            'created_at': '2026-12-14T00:00:00Z',
          }),
        ];

      await tester.pumpWidget(
        MaterialApp(home: VendorPayoutsScreen(apiService: api)),
      );
      await tester.pumpAndSettle();

      expect(find.text('Earnings & Payout Summary'), findsOneWidget);
      expect(find.text('Gross Earnings'), findsOneWidget);
      expect(find.text('Platform Commission'), findsOneWidget);
      expect(find.text('Net Earnings'), findsOneWidget);
      expect(find.textContaining('PO-001'), findsOneWidget);
      expect(find.textContaining('BK-001'), findsOneWidget);
      expect(find.text('PENDING'), findsOneWidget);
    },
  );

  testWidgets(
    'VendorPayoutsScreen renders empty and error states cleanly',
    (tester) async {
      final emptyApi = _FakeVendorPayoutApi();
      await tester.pumpWidget(
        MaterialApp(home: VendorPayoutsScreen(apiService: emptyApi)),
      );
      await tester.pumpAndSettle();
      expect(find.text('No Payout Records Yet'), findsOneWidget);

      final errApi = _FakeVendorPayoutApi(shouldFail: true);
      await tester.pumpWidget(
        MaterialApp(
          home: VendorPayoutsScreen(
            key: const ValueKey('err'),
            apiService: errApi,
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.textContaining('Network timeout'), findsOneWidget);
    },
  );

  testWidgets(
    'SuperAdminTransactionsScreen records manual payout with explicit confirmation',
    (tester) async {
      final api = _FakeSuperAdminPayoutApi();
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(body: SuperAdminTransactionsScreen(serviceOverride: api)),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Vendor Payouts'));
      await tester.pumpAndSettle();

      expect(find.text('Record Manual Payout'), findsOneWidget);
      await tester.tap(find.text('Record Manual Payout'));
      await tester.pumpAndSettle();

      // Without confirmation checkbox, submit shows validation message
      final fields = find.byType(TextField);
      await tester.enterText(fields.at(0), 'GCASH-20261214-001');
      await tester.enterText(fields.at(1), 'Verified manual GCash transfer.');
      await tester.tap(find.text('Confirm Manual Payout'));
      await tester.pumpAndSettle();
      expect(
        find.text('Please confirm the manual disbursement before submitting.'),
        findsOneWidget,
      );
      expect(api.completedPayoutId, isNull);

      // Check confirmation box and submit
      await tester.ensureVisible(find.byType(CheckboxListTile));
      await tester.tap(find.byType(CheckboxListTile));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Confirm Manual Payout'));
      await tester.tap(find.text('Confirm Manual Payout'));
      await tester.pumpAndSettle();

      expect(api.completedPayoutId, 'po-1');
      expect(api.completedRef, 'GCASH-20261214-001');
      expect(api.completedNotes, 'Verified manual GCash transfer.');
      expect(api.completedConfirmed, isTrue);
    },
  );
}
