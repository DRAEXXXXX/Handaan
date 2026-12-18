import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:frontend/core/services/handaan_api_client.dart';
import 'package:frontend/features/reviews_support/models/reviews_support_models.dart';
import 'package:frontend/features/reviews_support/screens/submit_review_sheet.dart';
import 'package:frontend/features/reviews_support/screens/support_center_screen.dart';
import 'package:frontend/features/reviews_support/screens/vendor_reviews_screen.dart';
import 'package:frontend/features/reviews_support/services/reviews_support_repository.dart';

class _FakeReviewsSupportRepository implements ReviewsSupportRepository {
  _FakeReviewsSupportRepository({
    this.reviews = const [],
    this.shouldFail = false,
  });

  List<ReviewModel> reviews;
  List<SupportTicketModel> tickets = const [];
  List<ComplaintModel> complaints = const [];
  bool shouldFail;

  @override
  Future<List<ReviewModel>> listMyReviews({
    int page = 1,
    int pageSize = 20,
  }) async {
    return reviews;
  }

  @override
  Future<PublicVendorReviewsPageModel> listPublicVendorReviews(
    String vendorId, {
    String? serviceId,
    int page = 1,
    int pageSize = 20,
  }) async {
    if (shouldFail) throw const HandaanApiException('Load failed');
    return PublicVendorReviewsPageModel(
      ratingSummary: RatingSummaryModel(
        vendorId: vendorId,
        averageScore: 4.5,
        totalReviews: reviews.length,
        fiveStarCount: reviews.length,
      ),
      items: reviews,
      page: page,
      pageSize: pageSize,
      total: reviews.length,
      hasMore: false,
    );
  }

  @override
  Future<PublicVendorReviewsPageModel> listVendorPortalReviews({
    int page = 1,
    int pageSize = 20,
  }) {
    return listPublicVendorReviews('vendor-1', page: page, pageSize: pageSize);
  }

  @override
  Future<ReviewModel> submitBookingReview(
    String bookingId, {
    required int ratingScore,
    String? title,
    required String comment,
  }) async {
    final created = ReviewModel(
      id: 'rev-${reviews.length + 1}',
      bookingId: bookingId,
      bookingReference: 'HB-001',
      customerId: 'cust-1',
      customerName: 'Alice Reyes',
      vendorId: 'vendor-1',
      vendorName: 'Davao Gourmet Catering',
      ratingScore: ratingScore,
      title: title,
      comment: comment,
      isPublished: true,
      createdAt: DateTime.utc(2026, 12, 13, 12, 0),
    );
    reviews = [...reviews, created];
    return created;
  }

  @override
  Future<ReviewModel> submitVendorResponse(
    String reviewId,
    String response,
  ) async {
    final idx = reviews.indexWhere((r) => r.id == reviewId);
    final old = reviews[idx];
    final updated = ReviewModel(
      id: old.id,
      bookingId: old.bookingId,
      bookingReference: old.bookingReference,
      customerId: old.customerId,
      customerName: old.customerName,
      vendorId: old.vendorId,
      vendorName: old.vendorName,
      ratingScore: old.ratingScore,
      title: old.title,
      comment: old.comment,
      isPublished: old.isPublished,
      vendorResponse: response,
      vendorRespondedAt: DateTime.utc(2026, 12, 13, 12, 30),
      createdAt: old.createdAt,
    );
    reviews = [
      for (var i = 0; i < reviews.length; i++)
        if (i == idx) updated else reviews[i],
    ];
    return updated;
  }

  @override
  Future<ComplaintPageModel> listMyComplaints({
    int page = 1,
    int pageSize = 20,
  }) async {
    if (shouldFail) throw const HandaanApiException('Support load failed');
    return ComplaintPageModel(
      items: complaints,
      page: page,
      pageSize: pageSize,
      total: complaints.length,
      hasMore: false,
    );
  }

  @override
  Future<SupportTicketPageModel> listMySupportTickets({
    int page = 1,
    int pageSize = 20,
  }) async {
    if (shouldFail) throw const HandaanApiException('Support load failed');
    return SupportTicketPageModel(
      items: tickets,
      page: page,
      pageSize: pageSize,
      total: tickets.length,
      hasMore: false,
    );
  }

  @override
  Future<ComplaintModel> submitComplaint({
    String? bookingId,
    required String subject,
    required String description,
  }) async {
    final created = ComplaintModel(
      id: 'comp-${complaints.length + 1}',
      bookingId: bookingId,
      bookingReference: bookingId != null ? 'HB-001' : null,
      complainantId: 'cust-1',
      subject: subject,
      description: description,
      status: 'submitted',
      createdAt: DateTime.utc(2026, 12, 13, 12, 0),
    );
    complaints = [...complaints, created];
    return created;
  }

  @override
  Future<SupportTicketModel> submitSupportTicket({
    required String subject,
    required String description,
    String priority = 'medium',
  }) async {
    final created = SupportTicketModel(
      id: 'tkt-${tickets.length + 1}',
      ticketReference: 'TKT-123456',
      userId: 'cust-1',
      subject: subject,
      description: description,
      priority: priority,
      status: 'open',
      createdAt: DateTime.utc(2026, 12, 13, 12, 0),
    );
    tickets = [...tickets, created];
    return created;
  }
}

void main() {
  test('LiveReviewsSupportRepository serializes and deserializes endpoints', () async {
    final requests = <String>[];
    final mockClient = MockClient((request) async {
      requests.add('${request.method} ${request.url.path}');
      if (request.method == 'POST' &&
          request.url.path == '/api/bookings/bk-1/review') {
        return http.Response(
          jsonEncode({
            'id': 'rev-1',
            'booking_id': 'bk-1',
            'booking_reference': 'HB-001',
            'customer_id': 'cust-1',
            'customer_name': 'Alice Reyes',
            'vendor_id': 'vendor-1',
            'vendor_name': 'Davao Gourmet Catering',
            'rating_score': 5,
            'title': 'Awesome',
            'comment': 'Great service',
            'is_published': true,
            'created_at': '2026-12-13T12:00:00Z',
          }),
          201,
        );
      }
      if (request.method == 'GET' &&
          request.url.path == '/api/marketplace/vendors/vendor-1/reviews') {
        return http.Response(
          jsonEncode({
            'rating_summary': {
              'vendor_id': 'vendor-1',
              'average_score': '5.00',
              'total_reviews': 1,
              'five_star_count': 1,
            },
            'items': [],
            'page': 1,
            'page_size': 20,
            'total': 1,
            'has_more': false,
          }),
          200,
        );
      }
      if (request.method == 'POST' && request.url.path == '/api/support-tickets') {
        return http.Response(
          jsonEncode({
            'id': 'tkt-1',
            'ticket_reference': 'TKT-ABC123',
            'user_id': 'cust-1',
            'subject': 'Billing question',
            'description': 'Need invoice PDF',
            'priority': 'medium',
            'status': 'open',
            'created_at': '2026-12-13T12:00:00Z',
          }),
          201,
        );
      }
      return http.Response('Not found', 404);
    });

    final apiClient = HandaanApiClient(
      httpClient: mockClient,
      baseUrl: 'http://127.0.0.1:8000',
      tokenProvider: () async => 'fake-token',
    );
    final repo = LiveReviewsSupportRepository(apiClient: apiClient);

    final review = await repo.submitBookingReview(
      'bk-1',
      ratingScore: 5,
      title: 'Awesome',
      comment: 'Great service',
    );
    expect(review.ratingScore, 5);

    final pub = await repo.listPublicVendorReviews('vendor-1');
    expect(pub.ratingSummary.averageScore, 5.0);

    final ticket = await repo.submitSupportTicket(
      subject: 'Billing question',
      description: 'Need invoice PDF',
    );
    expect(ticket.ticketReference, 'TKT-ABC123');
    expect(requests, [
      'POST /api/bookings/bk-1/review',
      'GET /api/marketplace/vendors/vendor-1/reviews',
      'POST /api/support-tickets',
    ]);
  });

  testWidgets('SubmitReviewDialog validates empty comment and submits review', (
    tester,
  ) async {
    final repo = _FakeReviewsSupportRepository();
    ReviewModel? result;

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Builder(
            builder: (context) => ElevatedButton(
              onPressed: () async {
                result = await showSubmitReviewDialog(
                  context,
                  bookingId: 'bk-1',
                  bookingReference: 'HB-001',
                  repository: repo,
                );
              },
              child: const Text('Open Review'),
            ),
          ),
        ),
      ),
    );

    await tester.tap(find.text('Open Review'));
    await tester.pumpAndSettle();

    // Empty comment blocked
    await tester.tap(find.text('Submit Review'));
    await tester.pumpAndSettle();
    expect(find.text('Please write a short review comment.'), findsOneWidget);

    await tester.enterText(
      find.widgetWithText(TextField, 'Your experience'),
      'Punctual and delicious food!',
    );
    await tester.tap(find.text('Submit Review'));
    await tester.pumpAndSettle();

    expect(result, isNotNull);
    expect(result!.comment, 'Punctual and delicious food!');
  });

  testWidgets('VendorReviewsScreen displays rating summary and vendor reply flow', (
    tester,
  ) async {
    final repo = _FakeReviewsSupportRepository(
      reviews: [
        ReviewModel(
          id: 'rev-1',
          bookingId: 'bk-1',
          bookingReference: 'HB-001',
          customerId: 'cust-1',
          customerName: 'Alice Reyes',
          vendorId: 'vendor-1',
          vendorName: 'Davao Gourmet Catering',
          ratingScore: 5,
          comment: 'Highly recommended!',
          isPublished: true,
          createdAt: DateTime.utc(2026, 12, 13, 12, 0),
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        home: VendorReviewsScreen(isVendorPortal: true, repository: repo),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('4.50'), findsOneWidget);
    expect(find.text('Highly recommended!'), findsOneWidget);
    expect(find.text('Reply'), findsOneWidget);

    await tester.tap(find.text('Reply'));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.widgetWithText(TextField, 'Your response'),
      'Thank you Alice!',
    );
    await tester.tap(find.text('Send Reply'));
    await tester.pumpAndSettle();

    expect(find.text('Vendor Response'), findsOneWidget);
    expect(find.text('Thank you Alice!'), findsOneWidget);
  });

  testWidgets('SupportCenterScreen loads tickets, retries error, and submits ticket', (
    tester,
  ) async {
    final repo = _FakeReviewsSupportRepository(shouldFail: true);

    await tester.pumpWidget(
      MaterialApp(home: SupportCenterScreen(repository: repo)),
    );
    await tester.pumpAndSettle();

    expect(find.text('Unable to load support records'), findsOneWidget);

    repo.shouldFail = false;
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.text('No support tickets submitted yet.'), findsOneWidget);

    await tester.tap(find.text('New Ticket'));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.widgetWithText(TextField, 'Subject'),
      'Receipt request',
    );
    await tester.enterText(
      find.widgetWithText(TextField, 'Description'),
      'Please send an official receipt.',
    );
    await tester.tap(find.text('Submit Ticket'));
    await tester.pumpAndSettle();

    expect(find.textContaining('TKT-123456'), findsOneWidget);
  });
}
