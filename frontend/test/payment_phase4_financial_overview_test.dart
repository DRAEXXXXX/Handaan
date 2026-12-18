import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/super_admin/models/super_admin_ops_models.dart';
import 'package:frontend/features/super_admin/screens/super_admin_transactions_screen.dart';
import 'package:frontend/features/super_admin/services/super_admin_ops_api_service.dart';

class _FakeFinancialOpsApi extends SuperAdminOpsApiService {
  _FakeFinancialOpsApi({this.shouldFail = false, this.empty = false}) : super();

  final bool shouldFail;
  final bool empty;
  int overviewCalls = 0;

  @override
  Future<SuperAdminFinancialOverview> getFinancialOverview({
    DateTime? startDate,
    DateTime? endDate,
    String? vendorId,
    String? paymentStatus,
  }) async {
    overviewCalls += 1;
    if (shouldFail) throw Exception('Server 500 error');
    if (empty) {
      return SuperAdminFinancialOverview.fromJson({
        'currency': 'PHP',
        'totalGrossPaymentVolume': '0.00',
        'totalPlatformCommissionsEarned': '0.00',
        'totalNetVendorEarnings': '0.00',
        'totalGatewayFeesRecorded': '0.00',
        'totalSuccessfulPayments': '0.00',
        'successfulPaymentCount': 0,
        'totalPendingPayments': '0.00',
        'pendingPaymentCount': 0,
        'totalRefundedAmounts': '0.00',
        'totalPendingRefunds': '0.00',
        'pendingRefundCount': 0,
        'totalCompletedRefunds': '0.00',
        'completedRefundCount': 0,
        'totalPendingPayouts': '0.00',
        'pendingPayoutCount': 0,
        'totalCompletedPayouts': '0.00',
        'completedPayoutCount': 0,
        'totalCancelledPayouts': '0.00',
        'cancelledPayoutCount': 0,
        'dailySummaries': const [],
        'monthlySummaries': const [],
      });
    }
    return SuperAdminFinancialOverview.fromJson({
      'currency': 'PHP',
      'totalGrossPaymentVolume': '30000.00',
      'totalPlatformCommissionsEarned': '2500.00',
      'totalNetVendorEarnings': '27500.00',
      'totalGatewayFeesRecorded': '500.00',
      'totalSuccessfulPayments': '30000.00',
      'successfulPaymentCount': 2,
      'totalPendingPayments': '5000.00',
      'pendingPaymentCount': 1,
      'totalRefundedAmounts': '15000.00',
      'totalPendingRefunds': '10000.00',
      'pendingRefundCount': 1,
      'totalCompletedRefunds': '15000.00',
      'completedRefundCount': 1,
      'totalPendingPayouts': '9500.00',
      'pendingPayoutCount': 1,
      'totalCompletedPayouts': '18000.00',
      'completedPayoutCount': 1,
      'totalCancelledPayouts': '13500.00',
      'cancelledPayoutCount': 1,
      'dailySummaries': [
        {
          'periodKey': '2026-12-11',
          'transactionCount': 1,
          'grossPaymentVolume': '10000.00',
          'platformCommissionsEarned': '500.00',
          'netVendorEarnings': '9500.00',
          'gatewayFeesRecorded': '150.00',
          'refundedAmount': '15000.00',
          'completedPayoutAmount': '0.00',
        },
      ],
      'monthlySummaries': [
        {
          'periodKey': '2026-12',
          'transactionCount': 2,
          'grossPaymentVolume': '30000.00',
          'platformCommissionsEarned': '2500.00',
          'netVendorEarnings': '27500.00',
          'gatewayFeesRecorded': '500.00',
          'refundedAmount': '15000.00',
          'completedPayoutAmount': '18000.00',
        },
      ],
    });
  }

  @override
  Future<SuperAdminTransactionPage> listTransactions({
    int page = 1,
    int pageSize = 20,
    String? paymentStatus,
    String? search,
  }) async {
    if (shouldFail) throw Exception('Server 500 error');
    return const SuperAdminTransactionPage(
      items: [],
      total: 0,
      page: 1,
      pageSize: 20,
      totalSettledGross: 0,
      totalPlatformCommission: 0,
    );
  }

  @override
  Future<SuperAdminPayoutPage> listPayouts({
    int page = 1,
    int pageSize = 20,
    String? payoutStatus,
    String? vendorId,
  }) async => const SuperAdminPayoutPage(
    items: [],
    total: 0,
    page: 1,
    pageSize: 20,
    totalPendingAmount: 0,
    totalPaidAmount: 0,
  );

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
}

void main() {
  testWidgets(
    'SuperAdminTransactionsScreen Overview tab displays financial KPIs, daily/monthly reports, and navigation',
    (tester) async {
      final api = _FakeFinancialOpsApi();
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SuperAdminTransactionsScreen(serviceOverride: api),
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Overview'));
      await tester.pumpAndSettle();

      expect(find.text('Gross Payment Volume'), findsOneWidget);
      expect(find.text('PHP 30000.00'), findsOneWidget);
      expect(find.text('Platform Commissions'), findsOneWidget);
      expect(find.text('PHP 2500.00'), findsOneWidget);
      expect(find.text('Net Vendor Earnings'), findsOneWidget);
      expect(find.text('PHP 27500.00'), findsOneWidget);

      await tester.drag(find.byType(ListView).first, const Offset(0, -400));
      await tester.pumpAndSettle();
      expect(find.textContaining('2026-12-11'), findsOneWidget);

      await tester.ensureVisible(find.text('Monthly'));
      await tester.tap(find.text('Monthly'));
      await tester.pumpAndSettle();
      expect(find.textContaining('2026-12 • 2 settled tx'), findsOneWidget);

      // Refresh triggers reload
      await tester.tap(find.text('Refresh'));
      await tester.pumpAndSettle();
      expect(api.overviewCalls, greaterThanOrEqualTo(2));

      // Navigation to Refunds history
      await tester.ensureVisible(find.text('View Refunds'));
      await tester.tap(find.text('View Refunds'));
      await tester.pumpAndSettle();
      expect(find.text('No Refund Requests'), findsOneWidget);
    },
  );

  testWidgets(
    'SuperAdminTransactionsScreen Overview handles empty and error states',
    (tester) async {
      final emptyApi = _FakeFinancialOpsApi(empty: true);
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SuperAdminTransactionsScreen(serviceOverride: emptyApi),
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('Overview'));
      await tester.pumpAndSettle();
      await tester.drag(find.byType(ListView).first, const Offset(0, -400));
      await tester.pumpAndSettle();
      expect(
        find.textContaining('No settled transactions, refunds, or payouts'),
        findsOneWidget,
      );

      final errApi = _FakeFinancialOpsApi(shouldFail: true);
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            key: const ValueKey('err'),
            body: SuperAdminTransactionsScreen(serviceOverride: errApi),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.textContaining('Server 500 error'), findsOneWidget);
    },
  );
}
