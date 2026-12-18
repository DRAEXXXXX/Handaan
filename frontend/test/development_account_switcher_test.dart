import 'dart:async';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:frontend/core/models/vendor_application.dart';
import 'package:frontend/core/navigation/account_destination_resolver.dart';
import 'package:frontend/core/services/two_factor_service.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/admin/screens/admin_dashboard_screen.dart';
import 'package:frontend/features/auth/screens/sign_in_screen.dart';
import 'package:frontend/features/dashboard/screens/dashboard_screen.dart';
import 'package:frontend/features/development/config/development_account_config.dart';
import 'package:frontend/features/development/screens/development_account_selector_screen.dart';
import 'package:frontend/features/development/services/development_account_service.dart';
import 'package:frontend/features/super_admin/screens/super_admin_shell_screen.dart';
import 'package:frontend/features/vendor_application/screens/vendor_applicant_dashboard_screen.dart';
import 'package:frontend/features/vendor_application/screens/vendor_dashboard_screen.dart';

List<DevelopmentAccountOption> _configuredTestAccounts() {
  return DevelopmentAccountConfig.accounts
      .map(
        (a) => DevelopmentAccountOption(
          type: a.type,
          label: a.label,
          description: a.description,
          icon: a.icon,
          accentColor: a.accentColor,
          backgroundColor: a.backgroundColor,
          identifier: a.identifier,
          password: 'TestDevPassword2026!',
          expectedDestination: a.expectedDestination,
        ),
      )
      .toList();
}

TwoFactorChallengeInfo _fakeChallenge(String email) {
  final now = DateTime.now();
  return TwoFactorChallengeInfo(
    channelLabel: 'Email',
    destination: email,
    expiresAt: now.add(const Duration(minutes: 5)),
    resendAvailableAt: now.add(const Duration(seconds: 30)),
    generatedCode: '123456',
  );
}

void main() {
  group('DevelopmentAccountConfig', () {
    test('is disabled by default and permanently blocked in release mode', () {
      expect(DevelopmentAccountConfig.isEnabled, isFalse);
      expect(
        DevelopmentAccountConfig.resolveEnabled(
          isReleaseBuild: false,
          developmentModeFlag: false,
        ),
        isFalse,
      );
      expect(
        DevelopmentAccountConfig.resolveEnabled(
          isReleaseBuild: true,
          developmentModeFlag: true,
        ),
        isFalse,
      );
      expect(
        DevelopmentAccountConfig.resolveEnabled(
          isReleaseBuild: false,
          developmentModeFlag: true,
        ),
        isTrue,
      );
    });

    test('exposes all 6 seeded account identifiers with zero hardcoded passwords', () {
      final accounts = DevelopmentAccountConfig.accounts;
      expect(accounts.length, 6);
      expect(
        accounts.map((a) => a.identifier).toList(),
        [
          'superadmin@handaan.local',
          'admin@handaan.local',
          'customer_dev',
          'verified@handaan.local',
          'applicant@handaan.local',
          'vendor@handaan.local',
        ],
      );
      for (final account in accounts) {
        expect(account.password, isEmpty);
        expect(account.hasCredentials, isFalse);
      }
    });

    test('rejects template placeholder passwords as unconfigured', () {
      final sample = DevelopmentAccountConfig.accounts.first;
      final placeholderOption = DevelopmentAccountOption(
        type: sample.type,
        label: sample.label,
        description: sample.description,
        icon: sample.icon,
        accentColor: sample.accentColor,
        backgroundColor: sample.backgroundColor,
        identifier: sample.identifier,
        password: '<REPLACE_WITH_LOCAL_DEV_PASSWORD>',
        expectedDestination: sample.expectedDestination,
      );
      expect(placeholderOption.hasCredentials, isFalse);
    });
  });

  group('AccountDestinationResolver', () {
    test('maps all six role/status states to their exact expected destinations', () {
      expect(
        AccountDestinationResolver.resolveTypeFromState(
          isSuperAdmin: true,
          isSystemAdmin: false,
          isApprovedVendor: false,
          isVerifiedCustomer: true,
          vendorApplicationStatus: VendorApplicationStatus.notApplied,
        ),
        AccountDestinationType.superAdmin,
      );
      expect(
        AccountDestinationResolver.buildDestination(
          AccountDestinationType.superAdmin,
        ),
        isA<SuperAdminShellScreen>(),
      );

      expect(
        AccountDestinationResolver.resolveTypeFromState(
          isSuperAdmin: false,
          isSystemAdmin: true,
          isApprovedVendor: false,
          isVerifiedCustomer: true,
          vendorApplicationStatus: VendorApplicationStatus.notApplied,
        ),
        AccountDestinationType.systemAdmin,
      );
      expect(
        AccountDestinationResolver.buildDestination(
          AccountDestinationType.systemAdmin,
        ),
        isA<AdminDashboardScreen>(),
      );

      expect(
        AccountDestinationResolver.resolveTypeFromState(
          isSuperAdmin: false,
          isSystemAdmin: false,
          isApprovedVendor: true,
          isVerifiedCustomer: true,
          vendorApplicationStatus: VendorApplicationStatus.approved,
        ),
        AccountDestinationType.approvedVendor,
      );
      expect(
        AccountDestinationResolver.buildDestination(
          AccountDestinationType.approvedVendor,
        ),
        isA<VendorDashboardScreen>(),
      );

      expect(
        AccountDestinationResolver.resolveTypeFromState(
          isSuperAdmin: false,
          isSystemAdmin: false,
          isApprovedVendor: false,
          isVerifiedCustomer: true,
          vendorApplicationStatus: VendorApplicationStatus.underReview,
        ),
        AccountDestinationType.vendorApplicant,
      );
      expect(
        AccountDestinationResolver.buildDestination(
          AccountDestinationType.vendorApplicant,
        ),
        isA<VendorApplicantDashboardScreen>(),
      );

      expect(
        AccountDestinationResolver.resolveTypeFromState(
          isSuperAdmin: false,
          isSystemAdmin: false,
          isApprovedVendor: false,
          isVerifiedCustomer: true,
          vendorApplicationStatus: VendorApplicationStatus.notApplied,
        ),
        AccountDestinationType.verifiedCustomer,
      );
      expect(
        AccountDestinationResolver.buildDestination(
          AccountDestinationType.verifiedCustomer,
        ),
        isA<DashboardScreen>(),
      );

      expect(
        AccountDestinationResolver.resolveTypeFromState(
          isSuperAdmin: false,
          isSystemAdmin: false,
          isApprovedVendor: false,
          isVerifiedCustomer: false,
          vendorApplicationStatus: VendorApplicationStatus.notApplied,
        ),
        AccountDestinationType.customer,
      );
      expect(
        AccountDestinationResolver.buildDestination(
          AccountDestinationType.customer,
        ),
        isA<DashboardScreen>(),
      );
    });
  });

  group('DevelopmentAccountService', () {
    test('blocks authentication when Development Mode is disabled', () async {
      final service = DevelopmentAccountService(isEnabledOverride: false);
      final account = _configuredTestAccounts().first;

      await expectLater(
        () => service.signInAs(account),
        throwsA(
          isA<DevelopmentAuthException>().having(
            (e) => e.message,
            'message',
            contains('disabled'),
          ),
        ),
      );
    });

    test('reports missing local credentials clearly', () async {
      final service = DevelopmentAccountService(isEnabledOverride: true);
      final unconfigured = DevelopmentAccountConfig.accounts.first;

      await expectLater(
        () => service.signInAs(unconfigured),
        throwsA(
          isA<DevelopmentAuthException>().having(
            (e) => e.message,
            'message',
            contains('config/dev_accounts.json'),
          ),
        ),
      );
    });

    for (final account in _configuredTestAccounts()) {
      test(
        'executes real signIn -> verifyCode -> complete2FA pipeline for ${account.label}',
        () async {
          final events = <String>[];
          String? verifiedCode;
          String? verifiedUid;

          final service = DevelopmentAccountService(
            isEnabledOverride: true,
            hasActiveSessionFn: () => true,
            signOutFn: () async => events.add('signOut'),
            signInWithIdentifierFn: ({required identifier, required password}) async {
              events.add('signIn:$identifier');
              return _fakeChallenge(identifier);
            },
            currentUidFn: () => 'uid_${account.type.name}',
            currentEmailFn: () => account.identifier,
            verifyTwoFactorCodeFn: ({required uid, required code}) async {
              events.add('verifyCode');
              verifiedUid = uid;
              verifiedCode = code;
            },
            completeTwoFactorFn: () async => events.add('complete2FA'),
            isAuthenticatedFn: () => true,
            hasLoadedProfileFn: () => true,
            resolveDestinationFn: () => account.expectedDestination,
          );

          final result = await service.signInAs(account);

          expect(events, [
            'signOut',
            'signIn:${account.identifier}',
            'verifyCode',
            'complete2FA',
          ]);
          expect(verifiedUid, 'uid_${account.type.name}');
          expect(verifiedCode, '123456');
          expect(result.destinationType, account.expectedDestination);
          expect(result.uid, 'uid_${account.type.name}');
        },
      );
    }

    test('surfaces FirebaseAuthException errors without simulating login', () async {
      final service = DevelopmentAccountService(
        isEnabledOverride: true,
        hasActiveSessionFn: () => false,
        signInWithIdentifierFn: ({required identifier, required password}) async {
          throw FirebaseAuthException(
            code: 'invalid-credential',
            message: 'Bad password',
          );
        },
      );

      await expectLater(
        () => service.signInAs(_configuredTestAccounts().first),
        throwsA(
          isA<DevelopmentAuthException>().having(
            (e) => e.message,
            'message',
            contains('invalid-credential'),
          ),
        ),
      );
    });

    test('signs out and throws when backend role/claims disagree with selected option', () async {
      var signOutCalls = 0;
      final systemAdminOption = _configuredTestAccounts().firstWhere(
        (a) => a.type == DevelopmentAccountType.systemAdmin,
      );

      final service = DevelopmentAccountService(
        isEnabledOverride: true,
        hasActiveSessionFn: () => false,
        signOutFn: () async => signOutCalls++,
        signInWithIdentifierFn: ({required identifier, required password}) async =>
            _fakeChallenge(identifier),
        currentUidFn: () => 'uid_wrong_role',
        verifyTwoFactorCodeFn: ({required uid, required code}) async {},
        completeTwoFactorFn: () async {},
        isAuthenticatedFn: () => true,
        hasLoadedProfileFn: () => true,
        // Simulates a misconfigured account resolving to Customer instead of System Admin.
        resolveDestinationFn: () => AccountDestinationType.customer,
      );

      await expectLater(
        () => service.signInAs(systemAdminOption),
        throwsA(
          isA<DevelopmentAuthException>().having(
            (e) => e.message,
            'message',
            contains('resolved to "Customer Home"'),
          ),
        ),
      );
      expect(signOutCalls, 1);
    });
  });

  group('Development Mode UI & Logout Widgets', () {
    testWidgets('SignInScreen hides Development Mode entry point by default / production', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: const SignInScreen(developmentModeEnabledOverride: false),
        ),
      );

      expect(find.text('Welcome Back'), findsOneWidget);
      expect(find.text('Proceed'), findsOneWidget);
      expect(find.text('Development Mode'), findsNothing);
      expect(find.text('Open Development Account Switcher'), findsNothing);
    });

    testWidgets('SignInScreen shows Development Mode entry point when enabled and navigates to selector', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: const SignInScreen(developmentModeEnabledOverride: true),
        ),
      );

      expect(find.text('Development Mode'), findsOneWidget);
      final button = find.text('Open Development Account Switcher');
      expect(button, findsOneWidget);

      await tester.ensureVisible(button);
      await tester.tap(button);
      await tester.pumpAndSettle();

      expect(find.text('Development Account Switcher'), findsOneWidget);
      expect(find.text('Development Environment Active'), findsOneWidget);
      expect(find.text('Super Admin'), findsOneWidget);
      expect(find.text('System Admin'), findsOneWidget);
      expect(find.text('Customer'), findsOneWidget);
      expect(find.text('Verified Customer'), findsOneWidget);
      expect(find.text('Vendor Applicant'), findsOneWidget);
      expect(find.text('Approved Vendor'), findsOneWidget);
    });

    testWidgets('DevelopmentAccountSelectorScreen displays loading state and errors cleanly', (
      WidgetTester tester,
    ) async {
      final completer = Completer<TwoFactorChallengeInfo>();
      final testAccounts = _configuredTestAccounts();

      final service = DevelopmentAccountService(
        isEnabledOverride: true,
        hasActiveSessionFn: () => false,
        signInWithIdentifierFn: ({required identifier, required password}) =>
            completer.future,
      );

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: DevelopmentAccountSelectorScreen(
            isEnabledOverride: true,
            accounts: testAccounts,
            service: service,
          ),
        ),
      );

      await tester.tap(find.text('Super Admin'));
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);

      completer.completeError(
        FirebaseAuthException(code: 'wrong-password', message: 'Wrong password'),
      );
      await tester.pumpAndSettle();

      expect(find.byType(CircularProgressIndicator), findsNothing);
      expect(find.textContaining('wrong-password'), findsOneWidget);
    });

    testWidgets('signOutToSignIn resets stack to DashboardScreen -> SignInScreen so guests can navigate back', (
      WidgetTester tester,
    ) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Builder(
            builder: (context) => Scaffold(
              body: Center(
                child: ElevatedButton(
                  onPressed: () =>
                      AccountDestinationResolver.signOutToSignIn(context),
                  child: const Text('Trigger Logout'),
                ),
              ),
            ),
          ),
        ),
      );

      await tester.tap(find.text('Trigger Logout'));
      await tester.pumpAndSettle();

      // User lands directly on SignInScreen after logout.
      expect(find.byType(SignInScreen), findsOneWidget);
      expect(find.text('Welcome Back'), findsOneWidget);

      // Guest can navigate back from SignInScreen to DashboardScreen.
      await tester.tap(find.byTooltip('Back'));
      await tester.pumpAndSettle();
      expect(find.byType(DashboardScreen), findsOneWidget);
    });
  });
}
