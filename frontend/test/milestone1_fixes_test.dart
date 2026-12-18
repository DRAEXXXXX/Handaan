import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/admin/models/admin_model.dart';
import 'package:frontend/features/admin/screens/admin_dashboard_screen.dart';
import 'package:frontend/features/admin/screens/customer_verification_screen.dart';
import 'package:frontend/features/admin/screens/vendor_applications_screen.dart';
import 'package:frontend/features/admin/services/verification_review_service.dart';
import 'package:frontend/features/admin/widgets/admin_review_widgets.dart';
import 'package:frontend/features/auth/screens/sign_up_screen.dart';
import 'package:frontend/features/auth/widgets/otp_code_input.dart';
import 'package:frontend/features/vendor_application/models/vendor_form_state.dart';
import 'package:frontend/features/vendor_application/widgets/step1_business_details.dart';
import 'package:frontend/features/vendor_application/widgets/step4_compliance_permits.dart';
import 'package:frontend/shared/widgets/app_navigation_drawer.dart';
import 'package:frontend/shared/widgets/app_role_drawer_builder.dart';
import 'package:frontend/shared/widgets/app_state_views.dart';
import 'package:frontend/shared/widgets/app_status_badge.dart';

void main() {
  group('Shared UI Primitives (M1)', () {
    testWidgets('AppStatusBadge maps statuses to expected labels cleanly', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: Column(
              children: [
                AppStatusBadge.fromStatus('approved'),
                AppStatusBadge.fromStatus('requires_additional_information'),
                AppStatusBadge.fromStatus('rejected'),
              ],
            ),
          ),
        ),
      );

      expect(find.text('Approved'), findsOneWidget);
      expect(find.text('Needs Info'), findsOneWidget);
      expect(find.text('Rejected'), findsOneWidget);
    });

    testWidgets('AppErrorBanner invokes retry callback when tapped', (
      WidgetTester tester,
    ) async {
      var retried = false;
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: AppErrorBanner(
              message: 'Failed to load data.',
              onRetry: () => retried = true,
            ),
          ),
        ),
      );

      await tester.tap(find.text('Retry'));
      expect(retried, isTrue);
    });

    testWidgets('AppEmptyState and AppPreviewBanner render clearly', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: const Scaffold(
            body: Column(
              children: [
                AppPreviewBanner(),
                Expanded(
                  child: AppEmptyState(
                    icon: Icons.inbox_outlined,
                    title: 'Nothing Here',
                    subtitle: 'No items available yet.',
                  ),
                ),
              ],
            ),
          ),
        ),
      );

      expect(find.text('Sample Marketplace Preview'), findsOneWidget);
      expect(find.text('Nothing Here'), findsOneWidget);
    });
  });

  group('Auth & OTP Input Fixes (M1)', () {
    testWidgets('OtpCodeInput supports 6-digit paste and narrow width without overflow', (
      WidgetTester tester,
    ) async {
      tester.view.physicalSize = const Size(320, 640);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      String? captured;
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: Padding(
              padding: const EdgeInsets.all(24),
              child: OtpCodeInput(
                errorText: 'Invalid code',
                onChanged: (value) => captured = value,
              ),
            ),
          ),
        ),
      );

      expect(find.byType(TextField), findsNWidgets(6));
      await tester.enterText(find.byType(TextField).first, '654321');
      await tester.pump();

      expect(captured, '654321');
      expect(find.text('Invalid code'), findsOneWidget);
    });

    testWidgets('SignUpScreen shows clickable Terms link and Sign In shortcut', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: const SignUpScreen(),
        ),
      );

      expect(find.text('View Terms and Conditions'), findsOneWidget);
      expect(find.text('Already have an account? Sign In'), findsOneWidget);

      await tester.ensureVisible(find.text('View Terms and Conditions'));
      await tester.tap(find.text('View Terms and Conditions'));
      await tester.pumpAndSettle();

      expect(find.text('Handaan Terms and Conditions'), findsOneWidget);
    });
  });

  group('Vendor Form Lifecycle & Coverage Field (M1)', () {
    testWidgets(
      'Step1BusinessDetails preserves controllers across rebuilds and keeps Service Coverage separate from Business Operating Address',
      (WidgetTester tester) async {
        final formKey = GlobalKey<FormState>();
        final formState = VendorFormState();
        addTearDown(formState.dispose);
        var rebuildCount = 0;

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: StatefulBuilder(
              builder: (context, setState) {
                return Scaffold(
                  body: SingleChildScrollView(
                    padding: const EdgeInsets.all(16),
                    child: Step1BusinessDetails(
                      formKey: formKey,
                      formState: formState,
                      onChanged: () => setState(() => rebuildCount++),
                    ),
                  ),
                );
              },
            ),
          ),
        );

        await tester.enterText(
          find.widgetWithText(TextFormField, 'Enter registered legal business name'),
          'Narra Events',
        );
        await tester.enterText(
          find.widgetWithText(
            TextFormField,
            'Street, Barangay, City, Province of primary premises',
          ),
          '88 Tagaytay Ridge Rd., Tagaytay City',
        );
        await tester.enterText(
          find.widgetWithText(
            TextFormField,
            'e.g. Metro Manila, CALABARZON, Davao City',
          ),
          'CALABARZON & Metro Manila',
        );

        // Trigger rebuild via dropdown change.
        await tester.ensureVisible(find.byType(DropdownButtonFormField<String>));
        await tester.pumpAndSettle();
        await tester.tap(find.byType(DropdownButtonFormField<String>));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Corporation').hitTestable());
        await tester.pumpAndSettle();

        expect(rebuildCount, 1);
        expect(formState.legalBusinessName, 'Narra Events');
        expect(
          formState.businessOperatingAddress,
          '88 Tagaytay Ridge Rd., Tagaytay City',
        );
        expect(formState.serviceCoverageArea, 'CALABARZON & Metro Manila');
      },
    );

    testWidgets('Step4CompliancePermits enforces strict 9 or 12-digit PH TIN', (
      WidgetTester tester,
    ) async {
      final formKey = GlobalKey<FormState>();
      final formState = VendorFormState();
      addTearDown(formState.dispose);

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: Step4CompliancePermits(
              formKey: formKey,
              formState: formState,
              onChanged: () {},
            ),
          ),
        ),
      );

      final tinField = find.widgetWithText(TextFormField, '123-456-789-000');
      await tester.enterText(tinField, '1234567890'); // 10 digits -> invalid
      expect(formKey.currentState!.validate(), isFalse);
      await tester.pump();
      expect(find.text('Enter a valid 9-digit or 12-digit TIN'), findsOneWidget);

      await tester.enterText(tinField, '123456789000'); // 12 digits -> valid
      expect(formKey.currentState!.validate(), isTrue);
    });
  });

  group('Admin Role Guards & Document Preview (M1)', () {
    testWidgets('System Admin screens render unauthorized view when signed out', (
      WidgetTester tester,
    ) async {
      for (final screen in [
        const AdminDashboardScreen(),
        const CustomerVerificationScreen(),
        const VendorApplicationsScreen(),
      ]) {
        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: screen,
          ),
        );
        await tester.pump();

        expect(
          find.text(
            'Administrator privileges are required to view this screen.',
          ),
          findsOneWidget,
        );
      }
    });

    testWidgets('AdminDocumentPreviewCard renders PDF details clearly', (
      WidgetTester tester,
    ) async {
      const doc = AuthorizedDocumentAccess(
        fileName: 'mayors_permit.pdf',
        sizeBytes: 204800,
        accessUrl: 'https://res.cloudinary.com/dfqsud2z/raw/upload/permit.pdf',
      );

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: const Scaffold(
            body: AdminDocumentPreviewCard(
              label: 'Business Permit / Compliance 1',
              document: doc,
            ),
          ),
        ),
      );

      expect(find.text('Business Permit / Compliance 1'), findsOneWidget);
      expect(find.textContaining('mayors_permit.pdf'), findsOneWidget);
      expect(find.textContaining('PDF document ready'), findsOneWidget);
      expect(find.byTooltip('Copy document URL'), findsOneWidget);
    });

    testWidgets(
      'Super Admin drawer aligns Soft-Deleted Accounts label cleanly',
      (WidgetTester tester) async {
        const superAdmin = AdminAccount(
          uid: 'super-1',
          firstName: 'Super',
          surname: 'Admin',
          email: 'superadmin@handaan.local',
          role: AdminRole.superAdmin,
          status: AdminStatus.active,
          permissions: ['*'],
        );

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: Builder(
              builder: (context) => Scaffold(
                appBar: AppBar(actions: const [AppDrawerMenuButton()]),
                endDrawer: buildRoleNavigationDrawer(
                  context,
                  activeItemId: 'super_administrators',
                  adminOverride: superAdmin,
                ),
              ),
            ),
          ),
        );

        await tester.tap(find.byIcon(Icons.menu));
        await tester.pumpAndSettle();

        expect(find.text('Soft-Deleted Accounts'), findsOneWidget);
        expect(find.text('System Administrator Account Management'), findsOneWidget);
        expect(find.text('Audit Trail'), findsOneWidget);
      },
    );
  });
}
