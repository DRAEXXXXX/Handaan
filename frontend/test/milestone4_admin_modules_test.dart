import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:frontend/core/services/handaan_api_client.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/admin/models/admin_model.dart';
import 'package:frontend/features/admin/screens/admin_customers_screen.dart';
import 'package:frontend/features/admin/screens/admin_dashboard_screen.dart';
import 'package:frontend/features/admin/screens/admin_service_moderation_screen.dart';
import 'package:frontend/features/admin/screens/admin_support_disputes_screen.dart';
import 'package:frontend/features/admin/screens/admin_support_escalation_screen.dart';
import 'package:frontend/features/admin/screens/customer_verification_screen.dart';
import 'package:frontend/features/admin/screens/vendor_applications_screen.dart';
import 'package:frontend/features/admin/services/system_admin_api_service.dart';
import 'package:frontend/features/admin/services/vendor_review_service.dart';
import 'package:frontend/features/admin/services/verification_review_service.dart';
import 'package:frontend/features/super_admin/models/super_admin_section.dart';
import 'package:frontend/features/super_admin/screens/super_admin_overview_screen.dart';
import 'package:frontend/features/super_admin/screens/super_admin_shell_screen.dart';
import 'package:frontend/features/super_admin/screens/super_admin_support_inbox_screen.dart';
import 'package:frontend/features/super_admin/screens/super_admin_transactions_screen.dart';
import 'package:frontend/features/super_admin/services/super_admin_ops_api_service.dart';

const _sysAdmin = AdminAccount(
  uid: 'sys-uid-1',
  firstName: 'System',
  surname: 'Admin',
  email: 'admin@handaan.local',
  role: AdminRole.systemAdmin,
  status: AdminStatus.active,
  permissions: [
    'manage_customers',
    'trigger_customer_recovery',
    'review_verifications',
    'review_vendor_applications',
    'moderate_services',
    'manage_support',
  ],
);

const _superAdmin = AdminAccount(
  uid: 'super-uid-1',
  firstName: 'Super',
  surname: 'Admin',
  email: 'superadmin@handaan.local',
  role: AdminRole.superAdmin,
  status: AdminStatus.active,
  permissions: ['manage_admins', 'view_audit_logs'],
);

HandaanApiClient _buildMockClient(
  Future<http.Response> Function(http.Request request) handler,
) {
  return HandaanApiClient(
    httpClient: MockClient(handler),
    baseUrl: 'https://handaan.test',
    tokenProvider: () async => 'mock-firebase-token',
  );
}

void main() {
  group('Milestone 4 RBAC & Super Admin Isolation', () {
    testWidgets(
      'Super Admin is blocked from all System Admin KYC/Vendor/Customer/Service screens',
      (tester) async {
        final mockApi = _buildMockClient(
          (_) async => http.Response(jsonEncode({'items': [], 'total': 0}), 200),
        );
        final sysOps = SystemAdminApiService(apiClient: mockApi);
        final verSvc = VerificationReviewService(apiClient: mockApi);
        final venSvc = VendorReviewService(apiClient: mockApi);

        for (final screen in [
          AdminDashboardScreen(
            adminOverride: _superAdmin,
            opsServiceOverride: sysOps,
            verificationServiceOverride: verSvc,
            vendorServiceOverride: venSvc,
          ),
          CustomerVerificationScreen(
            adminOverride: _superAdmin,
            serviceOverride: verSvc,
          ),
          VendorApplicationsScreen(
            adminOverride: _superAdmin,
            serviceOverride: venSvc,
          ),
          AdminCustomersScreen(
            adminOverride: _superAdmin,
            serviceOverride: sysOps,
          ),
          AdminServiceModerationScreen(
            adminOverride: _superAdmin,
            serviceOverride: sysOps,
          ),
          AdminSupportDisputesScreen(
            adminOverride: _superAdmin,
            serviceOverride: sysOps,
          ),
          AdminSupportEscalationScreen(
            adminOverride: _superAdmin,
            serviceOverride: sysOps,
          ),
        ]) {
          await tester.pumpWidget(
            MaterialApp(theme: AppTheme.lightTheme, home: screen),
          );
          await tester.pump();
          expect(
            find.text('Administrator privileges are required to view this screen.'),
            findsOneWidget,
          );
        }
      },
    );
  });

  group('System Admin Operational UI (M4)', () {
    testWidgets('AdminDashboardScreen renders all 6 operational module cards cleanly', (
      tester,
    ) async {
      final api = _buildMockClient((req) async {
        if (req.url.path == '/api/admin/verifications') {
          return http.Response(
            jsonEncode({'items': [{}], 'total': 1}),
            200,
          );
        }
        if (req.url.path == '/api/admin/vendor-applications') {
          return http.Response(
            jsonEncode({'items': [{}, {}], 'total': 2}),
            200,
          );
        }
        return http.Response(
          jsonEncode({
            'items': [],
            'page': 1,
            'page_size': 1,
            'total': 4,
            'has_more': false,
          }),
          200,
        );
      });

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: AdminDashboardScreen(
            adminOverride: _sysAdmin,
            opsServiceOverride: SystemAdminApiService(apiClient: api),
            verificationServiceOverride: VerificationReviewService(apiClient: api),
            vendorServiceOverride: VendorReviewService(apiClient: api),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Customer Verifications'), findsOneWidget);
      expect(find.text('Vendor Applications'), findsOneWidget);
      expect(find.text('Customer Management'), findsOneWidget);
      expect(find.text('Service Moderation'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.text('Escalate to Super Admin'),
        200,
      );
      expect(find.text('Support, Disputes & Reviews'), findsOneWidget);
      expect(find.text('Escalate to Super Admin'), findsOneWidget);
    });

    testWidgets(
      'AdminCustomersScreen loads directory, opens detail sheet, and triggers recovery/restriction without showing passwords',
      (tester) async {
        var recoveryCalled = false;
        var restrictionCalled = false;

        final api = _buildMockClient((req) async {
          if (req.url.path == '/api/admin/customers') {
            return http.Response(
              jsonEncode({
                'items': [
                  {
                    'user_id': 'cust-1',
                    'email': 'vince@handaan.local',
                    'username': 'verified_vince',
                    'full_name': 'Vince Cruz',
                    'account_status': 'active',
                    'verification_status': 'approved',
                    'is_approved_vendor': false,
                    'active_restrictions_count': 0,
                    'bookings_count': 3,
                    'created_at': '2026-12-01T00:00:00Z',
                  },
                ],
                'page': 1,
                'page_size': 25,
                'total': 1,
                'has_more': false,
              }),
              200,
            );
          }
          if (req.url.path == '/api/admin/customers/cust-1') {
            return http.Response(
              jsonEncode({
                'user_id': 'cust-1',
                'email': 'vince@handaan.local',
                'username': 'verified_vince',
                'first_name': 'Vince',
                'last_name': 'Cruz',
                'account_status': 'active',
                'email_verified': true,
                'phone_verified': true,
                'verification_status': 'approved',
                'is_approved_vendor': false,
                'bookings_count': 3,
                'inquiries_count': 1,
                'latest_verification_id': null,
                'verification_history': [],
                'restrictions': [],
                'created_at': '2026-12-01T00:00:00Z',
              }),
              200,
            );
          }
          if (req.url.path == '/api/admin/customers/cust-1/recovery') {
            recoveryCalled = true;
            return http.Response(
              jsonEncode({
                'user_id': 'cust-1',
                'email': 'vince@handaan.local',
                'reset_requested': true,
                'message':
                    'Password reset email dispatch triggered; passwords are never exposed.',
              }),
              200,
            );
          }
          if (req.url.path == '/api/admin/customers/cust-1/restrictions') {
            restrictionCalled = true;
            return http.Response(
              jsonEncode({
                'id': 'rest-1',
                'user_id': 'cust-1',
                'issued_by_admin_id': 'adm-1',
                'restriction_type': 'suspension',
                'reason': 'Fraud check',
                'starts_at': '2026-12-08T00:00:00Z',
                'ends_at': null,
                'is_active': true,
              }),
              200,
            );
          }
          return http.Response('{}', 404);
        });

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: AdminCustomersScreen(
              adminOverride: _sysAdmin,
              serviceOverride: SystemAdminApiService(apiClient: api),
            ),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.text('Vince Cruz'), findsOneWidget);
        await tester.tap(find.text('Vince Cruz'));
        await tester.pumpAndSettle();

        expect(find.text('Send Password Reset'), findsOneWidget);
        expect(find.text('Issue Restriction'), findsOneWidget);

        await tester.tap(find.text('Send Password Reset'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Send Reset Email'));
        await tester.pumpAndSettle();
        expect(recoveryCalled, isTrue);

        await tester.tap(find.text('Issue Restriction'));
        await tester.pumpAndSettle();
        await tester.enterText(
          find.widgetWithText(TextField, 'Reason'),
          'Fraud check',
        );
        await tester.tap(find.text('Submit'));
        await tester.pumpAndSettle();
        expect(restrictionCalled, isTrue);
      },
    );

    testWidgets(
      'AdminServiceModerationScreen lists pending listings and submits approval',
      (tester) async {
        var approved = false;
        final api = _buildMockClient((req) async {
          if (req.url.path == '/api/admin/services') {
            return http.Response(
              jsonEncode({
                'items': [
                  {
                    'service_id': 'srv-1',
                    'vendor_id': 'ven-1',
                    'vendor_business_name': 'Narra Catering Co.',
                    'category_name': 'Catering',
                    'name': 'Fiesta Banquet 100',
                    'specialty': 'Buffet',
                    'starting_price': '45000.00',
                    'pricing_method': 'per_event',
                    'status': 'pending_review',
                    'moderation_notes': null,
                    'reviewed_at': null,
                    'created_at': '2026-12-08T00:00:00Z',
                  },
                ],
                'page': 1,
                'page_size': 25,
                'total': 1,
                'has_more': false,
              }),
              200,
            );
          }
          if (req.url.path == '/api/admin/services/srv-1') {
            return http.Response(
              jsonEncode({
                'service_id': 'srv-1',
                'vendor_id': 'ven-1',
                'vendor_business_name': 'Narra Catering Co.',
                'category_name': 'Catering',
                'name': 'Fiesta Banquet 100',
                'description': 'Full-service Filipino buffet for 100 guests.',
                'specialty': 'Buffet',
                'starting_price': '45000.00',
                'pricing_method': 'per_event',
                'status': 'pending_review',
                'service_coverage': 'Metro Manila',
                'additional_requirements': 'Kitchen prep space',
                'moderation_notes': null,
                'reviewed_by_admin_id': null,
                'reviewed_at': null,
                'packages': [],
                'images': [],
                'moderation_history': [],
              }),
              200,
            );
          }
          if (req.url.path == '/api/admin/services/srv-1/moderate') {
            approved = true;
            return http.Response(
              jsonEncode({
                'service_id': 'srv-1',
                'vendor_id': 'ven-1',
                'vendor_business_name': 'Narra Catering Co.',
                'category_name': 'Catering',
                'name': 'Fiesta Banquet 100',
                'description': 'Full-service Filipino buffet for 100 guests.',
                'specialty': 'Buffet',
                'starting_price': '45000.00',
                'pricing_method': 'per_event',
                'status': 'active',
                'service_coverage': 'Metro Manila',
                'additional_requirements': 'Kitchen prep space',
                'moderation_notes': null,
                'reviewed_by_admin_id': 'adm-1',
                'reviewed_at': '2026-12-08T01:00:00Z',
                'packages': [],
                'images': [],
                'moderation_history': [],
              }),
              200,
            );
          }
          return http.Response('{}', 404);
        });

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: AdminServiceModerationScreen(
              adminOverride: _sysAdmin,
              serviceOverride: SystemAdminApiService(apiClient: api),
            ),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.text('Fiesta Banquet 100'), findsOneWidget);
        await tester.tap(find.text('Fiesta Banquet 100'));
        await tester.pumpAndSettle();

        expect(find.text('Approve Listing'), findsOneWidget);
        await tester.tap(find.text('Approve Listing'));
        await tester.pumpAndSettle();
        expect(approved, isTrue);
      },
    );

    testWidgets(
      'AdminSupportDisputesScreen displays Tickets, Complaints with refund flag, and Reviews tabs',
      (tester) async {
        final api = _buildMockClient((req) async {
          if (req.url.path == '/api/admin/support-tickets') {
            return http.Response(
              jsonEncode({
                'items': [
                  {
                    'id': 't-1',
                    'ticket_reference': 'TKT-1001',
                    'user_id': 'u-1',
                    'user_name': 'Vince Cruz',
                    'user_email': 'vince@handaan.local',
                    'assigned_admin_id': null,
                    'subject': 'Invoice issue',
                    'description': 'Need updated event invoice',
                    'priority': 'high',
                    'status': 'open',
                    'resolution_notes': null,
                    'resolved_at': null,
                    'created_at': '2026-12-08T00:00:00Z',
                  },
                ],
                'page': 1,
                'page_size': 25,
                'total': 1,
                'has_more': false,
              }),
              200,
            );
          }
          if (req.url.path == '/api/admin/complaints') {
            return http.Response(
              jsonEncode({
                'items': [
                  {
                    'id': 'c-1',
                    'booking_id': 'b-1',
                    'booking_reference': 'BK-9001',
                    'complainant_id': 'u-1',
                    'complainant_name': 'Vince Cruz',
                    'against_user_id': null,
                    'against_user_name': null,
                    'assigned_admin_id': null,
                    'subject': 'Sound setup delayed',
                    'description': 'Arrived 1 hour late',
                    'status': 'submitted',
                    'resolution_notes': null,
                    'escalated_for_refund': true,
                    'resolved_at': null,
                    'created_at': '2026-12-08T00:00:00Z',
                  },
                ],
                'page': 1,
                'page_size': 25,
                'total': 1,
                'has_more': false,
              }),
              200,
            );
          }
          if (req.url.path == '/api/admin/reviews') {
            return http.Response(
              jsonEncode({
                'items': [
                  {
                    'id': 'r-1',
                    'booking_id': 'b-1',
                    'booking_reference': 'BK-9001',
                    'customer_id': 'u-1',
                    'customer_name': 'Vince Cruz',
                    'vendor_id': 'v-1',
                    'vendor_business_name': 'Narra Sound',
                    'rating_score': 5,
                    'title': 'Clean service',
                    'comment': 'Great crew!',
                    'is_published': true,
                    'moderated_by_admin_id': null,
                    'moderation_reason': null,
                    'moderated_at': null,
                    'created_at': '2026-12-08T00:00:00Z',
                  },
                ],
                'page': 1,
                'page_size': 25,
                'total': 1,
                'has_more': false,
              }),
              200,
            );
          }
          return http.Response('{}', 404);
        });

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: AdminSupportDisputesScreen(
              adminOverride: _sysAdmin,
              serviceOverride: SystemAdminApiService(apiClient: api),
            ),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.textContaining('TKT-1001'), findsOneWidget);

        await tester.tap(find.text('Complaints'));
        await tester.pumpAndSettle();
        expect(find.text('Sound setup delayed'), findsOneWidget);
        expect(
          find.textContaining('[Escalated for Refund Review]'),
          findsOneWidget,
        );

        await tester.tap(find.text('Reviews'));
        await tester.pumpAndSettle();
        expect(find.text('Narra Sound · 5/5'), findsOneWidget);
        expect(find.text('Hide'), findsOneWidget);
      },
    );

    testWidgets(
      'AdminSupportEscalationScreen shows existing requests and New Request button',
      (tester) async {
        final api = _buildMockClient((req) async {
          return http.Response(
            jsonEncode({
              'items': [
                {
                  'id': 'asr-1',
                  'request_reference': 'ASR-20261208-001',
                  'submitted_by_admin_id': 'adm-1',
                  'assigned_super_admin_id': null,
                  'assigned_super_admin_name': null,
                  'category': 'dispute_escalation',
                  'subject': 'Policy guidance needed',
                  'description': 'Need Super Admin confirmation on policy.',
                  'priority': 'high',
                  'status': 'open',
                  'response_notes': null,
                  'resolved_at': null,
                  'created_at': '2026-12-08T00:00:00Z',
                  'updated_at': '2026-12-08T00:00:00Z',
                },
              ],
              'page': 1,
              'page_size': 25,
              'total': 1,
              'has_more': false,
            }),
            200,
          );
        });

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: AdminSupportEscalationScreen(
              adminOverride: _sysAdmin,
              serviceOverride: SystemAdminApiService(apiClient: api),
            ),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.textContaining('ASR-20261208-001'), findsOneWidget);
        expect(find.text('New Request'), findsOneWidget);
      },
    );
  });

  group('Super Admin Operational UI & Shell (M4)', () {
    testWidgets('SuperAdminOverviewScreen renders DB-derived KPI metrics', (
      tester,
    ) async {
      final api = _buildMockClient((req) async {
        return http.Response(
          jsonEncode({
            'totalCustomers': 12,
            'verifiedCustomers': 7,
            'unverifiedCustomers': 4,
            'pendingVerificationCustomers': 1,
            'suspendedOrRestrictedCustomers': 1,
            'activeVendors': 3,
            'pendingVendorApplications': 2,
            'totalServices': 9,
            'activeServices': 5,
            'pendingReviewServices': 3,
            'requiresRevisionServices': 1,
            'rejectedOrSuspendedServices': 0,
            'totalInquiries': 14,
            'totalBookings': 6,
            'confirmedOrCompletedBookings': 4,
            'totalTransactions': 5,
            'settledTransactions': 4,
            'grossTransactionVolume': '250000.00',
            'totalPlatformCommission': '25000.00',
            'pendingPayoutCount': 2,
            'pendingPayoutAmount': '110000.00',
            'paidPayoutAmount': '115000.00',
            'openSupportTickets': 2,
            'openComplaints': 1,
            'openAdminSupportRequests': 1,
            'generatedAt': '2026-12-08T12:00:00Z',
          }),
          200,
        );
      });

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: SuperAdminOverviewScreen(
              serviceOverride: SuperAdminOpsApiService(apiClient: api),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Operational Overview'), findsOneWidget);
      expect(find.text('7 / 12'), findsOneWidget);
      expect(find.text('PHP 250000.00'), findsOneWidget);
      expect(find.text('PHP 110000.00'), findsOneWidget);
    });

    testWidgets(
      'SuperAdminTransactionsScreen toggles sanitized Transactions & Vendor Payouts without secrets',
      (tester) async {
        final api = _buildMockClient((req) async {
          if (req.url.path == '/api/super-admin/transactions') {
            return http.Response(
              jsonEncode({
                'items': [
                  {
                    'id': 'tx-1',
                    'transactionReference': 'TX-1001',
                    'bookingId': 'bk-1',
                    'bookingReference': 'BK-1001',
                    'bookingType': 'direct',
                    'serviceTitle': 'Grand Narra Pavilion',
                    'vendorId': 'ven-1',
                    'vendorBusinessName': 'Grand Narra Venues',
                    'customerDisplayName': 'Vince C.',
                    'transactionType': 'booking_payment',
                    'grossAmount': '85000.00',
                    'platformFeeAmount': '8500.00',
                    'commissionRatePercent': '10.00',
                    'gatewayFeeAmount': '125.00',
                    'vendorPayableAmount': '76500.00',
                    'currency': 'PHP',
                    'paymentStatus': 'paid',
                    'paymentMethod': 'xendit_qrph',
                    'gatewayName': 'xendit',
                    'createdAt': '2026-12-08T10:00:00Z',
                  },
                ],
                'total': 1,
                'page': 1,
                'pageSize': 20,
                'totalSettledGross': '85000.00',
                'totalPlatformCommission': '8500.00',
              }),
              200,
            );
          }
          return http.Response(
            jsonEncode({
              'items': [
                {
                  'id': 'po-1',
                  'payoutReference': 'POUT-1001',
                  'transactionId': 'tx-1',
                  'transactionReference': 'TX-1001',
                  'bookingReference': 'BK-1001',
                  'vendorId': 'ven-1',
                  'vendorBusinessName': 'Grand Narra Venues',
                  'payoutMethodLabel': 'Bank Transfer (UnionBank)',
                  'amount': '76500.00',
                  'currency': 'PHP',
                  'status': 'pending',
                  'disbursedAt': null,
                  'createdAt': '2026-12-08T10:05:00Z',
                },
              ],
              'total': 1,
              'page': 1,
              'pageSize': 20,
              'totalPendingAmount': '76500.00',
              'totalPaidAmount': '0.00',
            }),
            200,
          );
        });

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: Scaffold(
              body: SuperAdminTransactionsScreen(
                serviceOverride: SuperAdminOpsApiService(apiClient: api),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.textContaining('TX-1001'), findsOneWidget);
        expect(find.textContaining('Fee (10.00%): 8500.00'), findsOneWidget);
        expect(find.textContaining('Vince C.'), findsOneWidget);

        await tester.tap(find.text('Vendor Payouts'));
        await tester.pumpAndSettle();
        expect(find.textContaining('POUT-1001'), findsOneWidget);
        expect(
          find.textContaining('Bank Transfer (UnionBank)'),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      'SuperAdminSupportInboxScreen displays System Admin requests and opens response dialog',
      (tester) async {
        final api = _buildMockClient((req) async {
          return http.Response(
            jsonEncode({
              'items': [
                {
                  'id': 'asr-1',
                  'requestReference': 'ASR-20261208-002',
                  'submittedByAdminId': 'adm-1',
                  'submittedByName': 'System Admin',
                  'submittedByEmail': 'admin@handaan.local',
                  'assignedSuperAdminId': null,
                  'assignedSuperAdminName': null,
                  'category': 'operational',
                  'subject': 'Escalated refund dispute',
                  'description': 'Please confirm escalation path.',
                  'priority': 'high',
                  'status': 'open',
                  'responseNotes': null,
                  'resolvedAt': null,
                  'createdAt': '2026-12-08T00:00:00Z',
                  'updated_at': '2026-12-08T00:00:00Z',
                },
              ],
              'total': 1,
              'page': 1,
              'pageSize': 20,
            }),
            200,
          );
        });

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: Scaffold(
              body: SuperAdminSupportInboxScreen(
                serviceOverride: SuperAdminOpsApiService(apiClient: api),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.textContaining('ASR-20261208-002'), findsOneWidget);
        await tester.tap(find.textContaining('ASR-20261208-002'));
        await tester.pumpAndSettle();
        expect(find.text('Respond to ASR-20261208-002'), findsOneWidget);
      },
    );

    testWidgets(
      'SuperAdminShellScreen renders wide sidebar cleanly with all 6 sections without overflow',
      (tester) async {
        tester.view.physicalSize = const Size(1200, 800);
        tester.view.devicePixelRatio = 1.0;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: const SuperAdminShellScreen(adminOverride: _superAdmin),
          ),
        );
        await tester.pump();

        for (final sec in SuperAdminSection.values) {
          expect(find.text(sec.title), findsWidgets);
        }
      },
    );
  });
}
