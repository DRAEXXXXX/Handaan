import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/features/bookings_payments/models/milestone3_models.dart';
import 'package:frontend/features/bookings_payments/screens/customer_bookings_screen.dart';
import 'package:frontend/features/bookings_payments/screens/transactions_history_screen.dart';
import 'package:frontend/features/bookings_payments/services/milestone3_api_service.dart';
import 'package:frontend/features/super_admin/models/super_admin_ops_models.dart';
import 'package:frontend/features/super_admin/screens/super_admin_transactions_screen.dart';
import 'package:frontend/features/super_admin/services/super_admin_ops_api_service.dart';

class _FakeMilestone3Api extends Milestone3ApiService {
  _FakeMilestone3Api() : super();

  String? submittedBookingId;
  String? submittedReason;
  List<RefundRecordModel> refunds = const [];

  @override
  Future<List<BookingModel>> listCustomerBookings() async => [
    BookingModel.fromJson({
      'id': 'bk-paid-1',
      'booking_reference': 'BK-PAID-001',
      'booking_type': 'direct',
      'customer_id': 'cust-1',
      'customer_name': 'Maria Santos',
      'vendor_id': 'ven-1',
      'vendor_business_name': 'Davao Feast Catering',
      'service_id': 'svc-1',
      'service_name': 'Grand Fiesta Buffet',
      'event_id': 'evt-1',
      'event_name': 'Santos Wedding',
      'booked_at': '2026-12-13T00:00:00Z',
      'service_date': '2027-03-20',
      'agreed_amount': 25000.0,
      'currency': 'PHP',
      'payment_status': 'paid',
      'booking_status': 'confirmed',
      'status_history': const [],
    }),
  ];

  @override
  Future<List<RefundRecordModel>> listMyRefunds() async => refunds;

  @override
  Future<RefundRecordModel> requestBookingRefund(
    String bookingId, {
    required String reason,
  }) async {
    submittedBookingId = bookingId;
    submittedReason = reason;
    final created = RefundRecordModel.fromJson({
      'id': 'ref-1',
      'refund_reference': 'REF-001',
      'booking_id': bookingId,
      'booking_reference': 'BK-PAID-001',
      'service_name': 'Grand Fiesta Buffet',
      'payment_id': 'pay-1',
      'transaction_id': 'tx-1',
      'amount': 25000.0,
      'currency': 'PHP',
      'reason': reason,
      'status': 'requested',
    });
    refunds = [created];
    return created;
  }

  @override
  Future<List<TransactionRecordModel>> listCustomerTransactions() async =>
      const [];
}

class _FakeSuperAdminOpsApi extends SuperAdminOpsApiService {
  _FakeSuperAdminOpsApi() : super();

  String? decidedRefundId;
  bool? decidedApprove;
  String? decidedReason;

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
  }) async => SuperAdminRefundPage.fromJson({
    'items': [
      {
        'id': 'ref-1',
        'refundReference': 'REF-001',
        'bookingId': 'bk-paid-1',
        'bookingReference': 'BK-PAID-001',
        'serviceTitle': 'Grand Fiesta Buffet',
        'customerId': 'cust-1',
        'customerDisplayName': 'Maria Santos',
        'vendorId': 'ven-1',
        'vendorBusinessName': 'Davao Feast Catering',
        'paymentId': 'pay-1',
        'paymentReference': 'PAY-001',
        'gatewayName': 'Xendit',
        'transactionId': 'tx-1',
        'amount': '25000.00',
        'currency': 'PHP',
        'reason': 'Venue rescheduled due to typhoon.',
        'status': 'requested',
        'payoutStatus': 'pending',
      },
    ],
    'total': 1,
    'page': 1,
    'pageSize': 20,
    'pendingCount': 1,
  });

  @override
  Future<SuperAdminRefundItem> decideRefund(
    String refundId, {
    required bool approve,
    required String decisionReason,
  }) async {
    decidedRefundId = refundId;
    decidedApprove = approve;
    decidedReason = decisionReason;
    return SuperAdminRefundItem.fromJson({
      'id': refundId,
      'refundReference': 'REF-001',
      'bookingId': 'bk-paid-1',
      'bookingReference': 'BK-PAID-001',
      'customerId': 'cust-1',
      'customerDisplayName': 'Maria Santos',
      'vendorId': 'ven-1',
      'vendorBusinessName': 'Davao Feast Catering',
      'paymentId': 'pay-1',
      'paymentReference': 'PAY-001',
      'gatewayName': 'Xendit',
      'transactionId': 'tx-1',
      'amount': '25000.00',
      'currency': 'PHP',
      'reason': 'Venue rescheduled due to typhoon.',
      'status': approve ? 'completed' : 'rejected',
      'decisionReason': decisionReason,
      'gatewayRefundReference': approve ? 'rfd_xnd_1' : null,
    });
  }
}

void main() {
  testWidgets(
    'CustomerBookingsScreen submits refund request for paid booking',
    (tester) async {
      final api = _FakeMilestone3Api();
      await tester.pumpWidget(
        MaterialApp(home: CustomerBookingsScreen(apiService: api)),
      );
      await tester.pumpAndSettle();

      expect(find.text('Request Cancellation / Refund'), findsOneWidget);
      await tester.tap(find.text('Request Cancellation / Refund'));
      await tester.pumpAndSettle();

      await tester.enterText(
        find.byType(TextField),
        'Venue rescheduled due to typhoon.',
      );
      await tester.tap(find.text('Submit Refund Request'));
      await tester.pumpAndSettle();

      expect(api.submittedBookingId, 'bk-paid-1');
      expect(api.submittedReason, 'Venue rescheduled due to typhoon.');
      expect(find.text('Refund: REQUESTED'), findsOneWidget);
    },
  );

  testWidgets(
    'TransactionsHistoryScreen displays refund status and decision reason',
    (tester) async {
      final api = _FakeMilestone3Api()
        ..refunds = [
          RefundRecordModel.fromJson({
            'id': 'ref-1',
            'refund_reference': 'REF-001',
            'booking_id': 'bk-paid-1',
            'booking_reference': 'BK-PAID-001',
            'service_name': 'Grand Fiesta Buffet',
            'payment_id': 'pay-1',
            'transaction_id': 'tx-1',
            'amount': 25000.0,
            'currency': 'PHP',
            'reason': 'Venue rescheduled due to typhoon.',
            'status': 'completed',
            'decision_reason': 'Verified force majeure event.',
            'gateway_refund_reference': 'rfd_xnd_1',
          }),
        ];

      await tester.pumpWidget(
        MaterialApp(home: TransactionsHistoryScreen(apiService: api)),
      );
      await tester.pumpAndSettle();

      expect(find.text('Refund Requests'), findsOneWidget);
      expect(find.text('REF-001'), findsOneWidget);
      expect(
        find.text('Admin Decision: Verified force majeure event.'),
        findsOneWidget,
      );
      expect(find.text('Gateway Refund Ref: rfd_xnd_1'), findsOneWidget);
    },
  );

  testWidgets(
    'SuperAdminTransactionsScreen reviews and approves refund request',
    (tester) async {
      final api = _FakeSuperAdminOpsApi();
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(body: SuperAdminTransactionsScreen(serviceOverride: api)),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Refunds (1)'), findsOneWidget);
      await tester.tap(find.text('Refunds (1)'));
      await tester.pumpAndSettle();

      expect(find.text('Approve & Refund'), findsOneWidget);
      await tester.tap(find.text('Approve & Refund'));
      await tester.pumpAndSettle();

      await tester.enterText(
        find.byType(TextField),
        'Approved full refund via Xendit.',
      );
      await tester.tap(find.text('Confirm Approve & Refund'));
      await tester.pumpAndSettle();

      expect(api.decidedRefundId, 'ref-1');
      expect(api.decidedApprove, isTrue);
      expect(api.decidedReason, 'Approved full refund via Xendit.');
    },
  );
}
