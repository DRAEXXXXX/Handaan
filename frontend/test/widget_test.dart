import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:frontend/core/services/auth_service.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/admin/models/admin_model.dart';
import 'package:frontend/features/admin/widgets/admin_app_bar.dart';
import 'package:frontend/features/admin/widgets/admin_application_card.dart';
import 'package:frontend/features/admin/widgets/admin_navigation_drawer.dart';
import 'package:frontend/features/admin/widgets/admin_status_badge.dart';
import 'package:frontend/features/auth/screens/sign_in_screen.dart';
import 'package:frontend/features/auth/screens/sign_up_screen.dart';
import 'package:frontend/features/auth/widgets/otp_code_input.dart';
import 'package:frontend/features/dashboard/widgets/dashboard_app_bar.dart';
import 'package:frontend/features/dashboard/widgets/guest_auth_sheet.dart';
import 'package:frontend/features/super_admin/widgets/admin_account_card.dart';
import 'package:frontend/features/super_admin/widgets/admin_invitation_form.dart';
import 'package:frontend/shared/widgets/app_navigation_drawer.dart';
import 'package:frontend/shared/widgets/app_text_field.dart';

void main() {
  testWidgets('DashboardAppBar opens Guest right-side drawer when tapped',
      (WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: Scaffold(
          appBar: const DashboardAppBar(isAuthenticated: false),
          endDrawer: AppNavigationDrawer(
            roleLabel: 'Guest',
            displayName: 'Explore Handaan',
            items: [
              AppDrawerItem(id: 'sign_up', label: 'Sign Up', onTap: () {}),
              AppDrawerItem(id: 'sign_in', label: 'Sign In', onTap: () {}),
              AppDrawerItem(id: 'settings', label: 'Settings', onTap: () {}),
            ],
          ),
        ),
      ),
    );

    expect(find.text('Handaan'), findsOneWidget);
    expect(find.text('Guest'), findsOneWidget);

    await tester.tap(find.byIcon(Icons.menu));
    await tester.pumpAndSettle();

    expect(find.text('Sign Up'), findsOneWidget);
    expect(find.text('Settings'), findsOneWidget);
    expect(find.text('Profile'), findsNothing);
    expect(find.text('Sign Out'), findsNothing);
  });

  testWidgets('DashboardAppBar opens Authenticated right-side drawer when tapped',
      (WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: Scaffold(
          appBar: const DashboardAppBar(isAuthenticated: true),
          endDrawer: AppNavigationDrawer(
            roleLabel: 'Customer',
            displayName: 'Carlo Mendoza',
            items: [
              AppDrawerItem(id: 'profile', label: 'Profile', onTap: () {}),
              AppDrawerItem(
                id: 'transaction_history',
                label: 'Transaction History',
                onTap: () {},
              ),
              AppDrawerItem(id: 'settings', label: 'Settings', onTap: () {}),
            ],
            onSignOut: () {},
          ),
        ),
      ),
    );

    expect(find.text('Signed In'), findsOneWidget);

    await tester.tap(find.byIcon(Icons.menu));
    await tester.pumpAndSettle();

    expect(find.text('Profile'), findsOneWidget);
    expect(find.text('Transaction History'), findsOneWidget);
    expect(find.text('Settings'), findsOneWidget);
    expect(find.text('Sign Out'), findsOneWidget);
  });

  testWidgets('GuestAuthSheet renders Sign Up, Sign In, and Dismiss',
      (WidgetTester tester) async {
    var dismissed = false;

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: Scaffold(
          bottomSheet: GuestAuthSheet(
            onSignUpTap: () {},
            onSignInTap: () {},
            onDismiss: () => dismissed = true,
          ),
        ),
      ),
    );

    expect(find.text('Sign Up'), findsOneWidget);
    expect(find.text('Sign In'), findsOneWidget);

    await tester.tap(find.byIcon(Icons.close));
    expect(dismissed, isTrue);
  });

  testWidgets('AppTextField obscureText has no visibility eye icon',
      (WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: const Scaffold(
          body: Padding(
            padding: EdgeInsets.all(16),
            child: AppTextField(
              label: 'Password',
              obscureText: true,
            ),
          ),
        ),
      ),
    );

    expect(find.byIcon(Icons.visibility), findsNothing);
    expect(find.byIcon(Icons.visibility_off), findsNothing);
  });

  testWidgets('SignUpScreen and SignInScreen render without CAPTCHA',
      (WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: const SignUpScreen(),
      ),
    );

    expect(find.text('CAPTCHA Verification'), findsNothing);
    expect(find.text('Create Account'), findsOneWidget);

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: const SignInScreen(),
      ),
    );

    expect(find.text('CAPTCHA Verification'), findsNothing);
    expect(find.text('Proceed'), findsOneWidget);
  });

  testWidgets('OtpCodeInput renders 6 digit fields cleanly',
      (WidgetTester tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: Scaffold(
          body: OtpCodeInput(onChanged: (_) {}),
        ),
      ),
    );

    expect(find.byType(TextField), findsNWidgets(6));
  });

  testWidgets('Admin UI components render role-aware controls cleanly',
      (WidgetTester tester) async {
    const superAdmin = AdminAccount(
      uid: 'sup-1',
      firstName: 'Lead',
      surname: 'Admin',
      email: 'lead@handaan.ph',
      role: AdminRole.superAdmin,
      status: AdminStatus.active,
      permissions: ['*'],
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.lightTheme,
        home: Scaffold(
          appBar: const AdminAppBar(
            title: 'Super Admin',
            role: AdminRole.superAdmin,
          ),
          endDrawer: const AdminNavigationDrawer(
            admin: superAdmin,
            currentRoute: 'super_dashboard',
          ),
          body: ListView(
            children: [
              const AdminStatusBadge(
                status: 'requires_additional_information',
              ),
              AdminApplicationCard(
                title: 'Sample Venue',
                subtitle: 'Applicant',
                status: 'under_review',
                onTap: () {},
              ),
              AdminAccountCard(
                account: const AdminAccount(
                  uid: 'sys-1',
                  firstName: 'Sys',
                  surname: 'Reviewer',
                  email: 'reviewer@handaan.ph',
                  role: AdminRole.systemAdmin,
                  status: AdminStatus.active,
                  permissions: ['review_verifications'],
                ),
                onToggleStatus: () {},
              ),
              AdminInvitationForm(
                onSubmit: ({
                  required firstName,
                  required surname,
                  required email,
                }) async {},
              ),
            ],
          ),
        ),
      ),
    );

    expect(find.text('Super Admin'), findsWidgets);
    expect(find.text('Needs Info'), findsOneWidget);
    expect(find.text('Under Review'), findsOneWidget);
    expect(find.text('Suspend'), findsOneWidget);
    expect(find.text('Send System Admin Invitation'), findsOneWidget);
  });

  test('AuthService.formatAuthException exposes Firebase error code in debug mode',
      () {
    final msg = AuthService.formatAuthException(
      FirebaseAuthException(
        code: 'invalid-credential',
        message: 'The supplied auth credential is incorrect, malformed or has expired.',
      ),
    );
    expect(msg, contains('[invalid-credential]'));
  });
}
