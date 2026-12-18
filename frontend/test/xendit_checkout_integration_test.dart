import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:frontend/features/bookings_payments/models/milestone3_models.dart';
import 'package:frontend/features/bookings_payments/screens/customer_bookings_screen.dart';
import 'package:frontend/features/bookings_payments/services/milestone3_api_service.dart';

class _FakeXenditApiService extends Milestone3ApiService {
  _FakeXenditApiService({required this.bookings});

  List<BookingModel> bookings;
  int initiateCalls = 0;
  int verifyCalls = 0;
  String nextVerifiedStatus = 'pending';

  @override
  Future<List<BookingModel>> listCustomerBookings() async => bookings;

  @override
  Future<PaymentSessionModel> initiateXenditPayment(
    String bookingId, {
    String paymentMethod = 'xendit_qrph',
  }) async {
    initiateCalls += 1;
    return PaymentSessionModel(
      paymentId: 'pay-1',
      transactionId: 'tx-1',
      bookingId: bookingId,
      paymentReference: 'PAY-XND-001',
      gatewayName: 'xendit',
      gatewayTransactionReference: 'xnd_inv_1',
      checkoutUrl: 'https://checkout-staging.xendit.co/web/xnd_inv_1',
      amount: 10000,
      currency: 'PHP',
      status: 'pending',
      platformFeeRatePercent: 10,
      platformFeeAmount: 1000,
      vendorPayableAmount: 9000,
    );
  }

  @override
  Future<PaymentSessionModel> verifyPaymentStatus(String paymentId) async {
    verifyCalls += 1;
    if (nextVerifiedStatus == 'paid') {
      bookings = [
        BookingModel(
          id: bookings.first.id,
          bookingReference: bookings.first.bookingReference,
          bookingType: bookings.first.bookingType,
          customerId: bookings.first.customerId,
          customerName: bookings.first.customerName,
          vendorId: bookings.first.vendorId,
          vendorBusinessName: bookings.first.vendorBusinessName,
          serviceId: bookings.first.serviceId,
          serviceName: bookings.first.serviceName,
          eventId: bookings.first.eventId,
          eventName: bookings.first.eventName,
          serviceDate: bookings.first.serviceDate,
          bookedAt: bookings.first.bookedAt,
          agreedAmount: bookings.first.agreedAmount,
          currency: bookings.first.currency,
          bookingStatus: 'confirmed',
          paymentStatus: 'paid',
          latestPaymentId: paymentId,
          statusHistory: const [],
        ),
      ];
    }
    return PaymentSessionModel(
      paymentId: paymentId,
      transactionId: 'tx-1',
      bookingId: bookings.first.id,
      paymentReference: 'PAY-XND-001',
      gatewayName: 'xendit',
      gatewayTransactionReference: 'xnd_inv_1',
      checkoutUrl: 'https://checkout-staging.xendit.co/web/xnd_inv_1',
      amount: 10000,
      currency: 'PHP',
      status: nextVerifiedStatus,
      platformFeeRatePercent: 10,
      platformFeeAmount: 1000,
      vendorPayableAmount: 9000,
    );
  }
}

BookingModel _pendingBooking() {
  return BookingModel(
    id: 'bk-1',
    bookingReference: 'HB-001',
    bookingType: 'direct',
    customerId: 'cust-1',
    customerName: 'Ana Cruz',
    vendorId: 'vend-1',
    vendorBusinessName: 'Davao Catering',
    serviceId: 'svc-1',
    serviceName: 'Grand Buffet',
    eventId: 'ev-1',
    eventName: 'Birthday',
    serviceDate: '2027-01-15',
    bookedAt: '2026-12-14T02:00:00Z',
    agreedAmount: 10000,
    currency: 'PHP',
    bookingStatus: 'awaiting_payment',
    paymentStatus: 'pending',
    statusHistory: const [],
  );
}

void main() {
  test('parseValidXenditCheckoutUri allows HTTPS Xendit domains only', () {
    expect(
      CustomerBookingsScreen.parseValidXenditCheckoutUri(
        'https://checkout-staging.xendit.co/web/inv123',
      ),
      isNotNull,
    );
    expect(
      CustomerBookingsScreen.parseValidXenditCheckoutUri(
        'https://checkout.xendit.co/web/inv123',
      ),
      isNotNull,
    );
    expect(
      CustomerBookingsScreen.parseValidXenditCheckoutUri(
        'http://checkout.xendit.co/web/inv123',
      ),
      isNull,
    );
    expect(
      CustomerBookingsScreen.parseValidXenditCheckoutUri(
        'https://evil.example.com/phish',
      ),
      isNull,
    );
  });

  testWidgets(
    'CustomerBookingsScreen launches Xendit checkout URL, handles failure, and verifies on app resume',
    (tester) async {
      final api = _FakeXenditApiService(bookings: [_pendingBooking()]);
      final launchedUris = <Uri>[];
      var launchResult = false;

      await tester.pumpWidget(
        MaterialApp(
          home: CustomerBookingsScreen(
            apiService: api,
            launchCheckoutUrlOverride: (uri) async {
              launchedUris.add(uri);
              return launchResult;
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Pay via Xendit'));
      await tester.pumpAndSettle();

      // First launch fails -> displays clear fallback message without marking paid
      await tester.tap(find.text('Create Xendit Invoice'));
      await tester.pumpAndSettle();
      expect(api.initiateCalls, 1);
      expect(launchedUris.length, 1);
      expect(
        find.text(
          'Could not open external browser. Tap Open Xendit Checkout or Copy URL.',
        ),
        findsOneWidget,
      );

      // Re-tap Open Xendit Checkout succeeds -> return from browser triggers server verify
      launchResult = true;
      await tester.tap(find.text('Open Xendit Checkout'));
      await tester.pumpAndSettle();
      expect(launchedUris.length, 2);

      api.nextVerifiedStatus = 'paid';
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();

      expect(api.verifyCalls, 1);
      expect(find.text('Payment status after return: PAID'), findsOneWidget);
    },
  );

  testWidgets(
    'Payment dialog handles PlatformException channel-error, small screen 320x533 without overflow, and Copy URL fallback',
    (tester) async {
      tester.view.physicalSize = const Size(320, 533);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final booking = BookingModel.fromJson({
        'id': 'bk-small',
        'booking_reference': 'BK-SMALL-01',
        'booking_type': 'direct',
        'customer_id': 'cust-1',
        'customer_name': 'Maria',
        'vendor_id': 'ven-1',
        'vendor_business_name': 'Davao Feast',
        'service_id': 'svc-1',
        'service_name': 'Grand Fiesta Buffet Package',
        'event_id': 'evt-1',
        'event_name': 'Wedding',
        'booked_at': '2026-12-13T00:00:00Z',
        'service_date': '2027-03-20',
        'agreed_amount': 25000.0,
        'currency': 'PHP',
        'payment_status': 'pending',
        'booking_status': 'awaiting_payment',
        'status_history': const [],
      });
      final api = _FakeXenditApiService(bookings: [booking]);

      await tester.pumpWidget(
        MaterialApp(
          home: CustomerBookingsScreen(
            apiService: api,
            launchCheckoutUrlOverride: (_) async {
              throw PlatformException(
                code: 'channel-error',
                message:
                    'Unable to establish connection on channel: dev.flutter.pigeon.url_launcher_android.UrlLauncherApi.launchUrl',
              );
            },
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.text('Pay via Xendit'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      await tester.tap(find.text('Create Xendit Invoice'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);

      expect(
        find.text(
          'Could not open external browser. Tap Open Xendit Checkout or Copy URL.',
        ),
        findsOneWidget,
      );
      expect(find.text('Copy URL'), findsOneWidget);
      expect(find.text('Verify Status with Server'), findsOneWidget);
    },
  );

  testWidgets(
    'Cancelled booking hides Pay via Xendit and Verify Payment actions',
    (tester) async {
      final cancelledBooking = BookingModel.fromJson({
        'id': 'bk-cancelled',
        'booking_reference': 'BK-CANC-01',
        'booking_type': 'direct',
        'customer_id': 'cust-1',
        'customer_name': 'Maria',
        'vendor_id': 'ven-1',
        'vendor_business_name': 'Davao Feast',
        'service_id': 'svc-1',
        'service_name': 'Grand Fiesta Buffet',
        'event_id': 'evt-1',
        'event_name': 'Wedding',
        'booked_at': '2026-12-13T00:00:00Z',
        'service_date': '2027-03-20',
        'agreed_amount': 25000.0,
        'currency': 'PHP',
        'payment_status': 'pending',
        'booking_status': 'cancelled',
        'latest_payment_id': 'pay-old-1',
        'status_history': const [],
      });
      final api = _FakeXenditApiService(bookings: [cancelledBooking]);

      await tester.pumpWidget(
        MaterialApp(home: CustomerBookingsScreen(apiService: api)),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('BK-CANC-01'), findsOneWidget);
      expect(find.text('Pay via Xendit'), findsNothing);
      expect(find.text('Verify Payment'), findsNothing);
    },
  );
}
