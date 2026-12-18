import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/admin/models/admin_model.dart';
import 'package:frontend/features/admin/widgets/admin_app_bar.dart';
import 'package:frontend/features/admin/widgets/admin_navigation_drawer.dart';
import 'package:frontend/features/super_admin/models/audit_trail_model.dart';
import 'package:frontend/features/super_admin/models/soft_deleted_admin_model.dart';
import 'package:frontend/features/super_admin/models/super_admin_section.dart';
import 'package:frontend/features/super_admin/models/system_admin_model.dart';
import 'package:frontend/features/super_admin/screens/super_admin_shell_screen.dart';
import 'package:frontend/features/super_admin/widgets/super_admin_sidebar.dart';
import 'package:frontend/shared/widgets/app_navigation_drawer.dart';

void main() {
  group('Super Admin models', () {
    test('SystemAdminAccount parses camelCase backend response', () {
      final account = SystemAdminAccount.fromJson({
        'id': 'admin-1',
        'userId': 'user-1',
        'firstName': 'Jane',
        'lastName': 'Doe',
        'email': 'jane.doe@example.com',
        'username': 'jane_doe',
        'contactNumber': '+63 917 000 0000',
        'role': 'system_admin',
        'accountStatus': 'active',
        'createdAt': '2026-12-04T01:00:00Z',
        'updatedAt': '2026-12-04T02:00:00Z',
      });

      expect(account.fullName, 'Jane Doe');
      expect(account.role.label, 'System Admin');
      expect(account.isActive, isTrue);
      expect(account.contactNumber, '+63 917 000 0000');
    });

    test('SoftDeletedAdminRecord includes deletion provenance', () {
      final record = SoftDeletedAdminRecord.fromJson({
        'id': 'record-1',
        'originalAdminId': 'admin-1',
        'userId': 'user-1',
        'firstName': 'Jane',
        'lastName': 'Doe',
        'email': 'jane.doe@example.com',
        'username': 'jane_doe',
        'originalRole': 'system_admin',
        'deletionDate': '2026-12-04T03:00:00Z',
        'deletedBy': 'admin-0',
        'deletedByName': 'Super Admin',
        'deletionReason': 'Policy violation',
        'previousAccountStatus': 'active',
        'restorationStatus': 'pending',
      });

      expect(record.canRestore, isTrue);
      expect(record.deletedByName, 'Super Admin');
      expect(record.deletionReason, 'Policy violation');
      expect(record.originalRole.label, 'System Admin');
    });

    test('AuditTrailPage parses status, action, severity and metadata', () {
      final page = AuditTrailPage.fromJson({
        'items': [
          {
            'id': 'audit-1',
            'userId': 'user-1',
            'userName': 'Super Admin',
            'actorRole': 'super_admin',
            'dateTime': '2026-12-04T04:00:00Z',
            'status': 'failed',
            'actionType': 'account_management',
            'severity': 'critical',
            'targetEntity': 'administrator',
            'targetId': 'admin-1',
            'description': 'Soft-delete attempt',
            'failureReason': 'Final active Super Admin protection',
            'metadata': {'reason': 'test'},
            'correlationId': 'corr-1',
          }
        ],
        'page': 1,
        'pageSize': 20,
        'total': 1,
        'hasMore': false,
      });

      expect(page.items, hasLength(1));
      final entry = page.items.first;
      expect(entry.status, AuditEntryStatus.failed);
      expect(entry.actionType, AuditActionCategory.accountManagement);
      expect(entry.severity, AuditSeverityLevel.critical);
      expect(entry.metadata?['reason'], 'test');
      expect(entry.correlationId, 'corr-1');
    });

    test('AuditTrailFilter serializes only applied filters in UTC', () {
      final filter = AuditTrailFilter(
        user: '  Super Admin ',
        startDate: DateTime.utc(2026, 1, 1),
        endDate: DateTime.utc(2026, 1, 2, 23, 59, 59),
        status: AuditEntryStatus.success,
        actionType: AuditActionCategory.paymentManagement,
        severity: AuditSeverityLevel.high,
        actorRole: 'super_admin',
        targetEntity: 'administrator',
        targetId: 'admin-1',
      );

      final params = filter.toQueryParameters();
      expect(params['user'], 'Super Admin');
      expect(params['startDate'], '2026-01-01T00:00:00.000Z');
      expect(params['endDate'], '2026-01-02T23:59:59.000Z');
      expect(params['status'], 'success');
      expect(params['actionType'], 'payment_management');
      expect(params['severity'], 'high');
      expect(params['actorRole'], 'super_admin');
      expect(params['targetId'], 'admin-1');
      expect(const AuditTrailFilter().toQueryParameters(), isEmpty);
    });
  });

  group('Super Admin sidebar', () {
    testWidgets('shows only the three permitted sections and collapses',
        (WidgetTester tester) async {
      var collapsed = false;

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: SuperAdminSidebar(
              selected: SuperAdminSection.administrators,
              collapsed: false,
              onSelect: (_) {},
              onToggleCollapse: () => collapsed = true,
            ),
          ),
        ),
      );

      expect(find.text(SuperAdminSection.administrators.title), findsOneWidget);
      expect(find.text(SuperAdminSection.softDeleted.title), findsOneWidget);
      expect(find.text(SuperAdminSection.auditTrail.title), findsOneWidget);
      expect(find.text('Super Admin Overview'), findsNothing);
      expect(find.text('Customer Verifications'), findsNothing);

      await tester.tap(find.byTooltip('Collapse sidebar'));
      expect(collapsed, isTrue);

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: SuperAdminSidebar(
              selected: SuperAdminSection.auditTrail,
              collapsed: true,
              onSelect: (_) {},
              onToggleCollapse: () {},
            ),
          ),
        ),
      );

      expect(find.text(SuperAdminSection.administrators.title), findsNothing);
      expect(find.text(SuperAdminSection.auditTrail.title), findsNothing);
      expect(find.byIcon(SuperAdminSection.administrators.icon), findsOneWidget);
      expect(find.byIcon(SuperAdminSection.softDeleted.icon), findsOneWidget);
      expect(find.byIcon(SuperAdminSection.auditTrail.icon), findsOneWidget);
    });
  });

  group('Model serialization aliases and round-trips', () {
    test('SystemAdminModel, SoftDeletedAdminModel, AuditTrailModel round-trip', () {
      final admin = SystemAdminModel.fromMap({
        'id': 'adm-1',
        'userId': 'usr-1',
        'firstName': 'Marco',
        'lastName': 'Reyes',
        'email': 'marco@handaan.local',
        'username': 'marco_admin',
        'contactNumber': '+639170001111',
        'role': 'system_admin',
        'accountStatus': 'active',
        'createdAt': '2026-12-04T01:00:00Z',
        'updatedAt': '2026-12-04T02:00:00Z',
      });
      final updatedAdmin = admin.copyWith(firstName: 'Mark');
      expect(updatedAdmin.toMap()['firstName'], 'Mark');
      expect(updatedAdmin.toJson()['username'], 'marco_admin');

      final deleted = SoftDeletedAdminModel.fromMap({
        'id': 'del-1',
        'originalAdminId': 'adm-1',
        'userId': 'usr-1',
        'firstName': 'Marco',
        'lastName': 'Reyes',
        'email': 'marco@handaan.local',
        'username': 'marco_admin',
        'originalRole': 'system_admin',
        'deletionDate': '2026-12-04T03:00:00Z',
        'deletedBy': 'super-1',
        'deletionReason': 'Access rotation',
        'previousAccountStatus': 'active',
        'restorationStatus': 'pending',
      });
      final restoredCopy = deleted.copyWith(
        restorationStatus: SoftDeletionStatus.restored,
      );
      expect(restoredCopy.toMap()['restorationStatus'], 'restored');

      final audit = AuditTrailModel.fromMap({
        'id': 'aud-1',
        'userId': 'usr-1',
        'userName': 'Super Admin',
        'actorRole': 'super_admin',
        'dateTime': '2026-12-04T04:00:00Z',
        'status': AuditStatus.success.value,
        'actionType': AuditActionType.accountManagement.value,
        'severity': AuditSeverity.high.value,
        'description': 'Created admin',
      });
      expect(audit.copyWith(description: 'Updated').toJson()['status'], 'success');
    });
  });

  group('Shared right-side collapsible tree drawer', () {
    testWidgets(
        'renders reusable right-side drawer with collapsible parent tree and > icons',
        (WidgetTester tester) async {
      SuperAdminSection? selectedSection;
      var openedProfile = false;
      var openedHistory = false;
      var openedSettings = false;

      tester.view.physicalSize = const Size(420, 840);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            appBar: AppBar(
              automaticallyImplyLeading: false,
              title: const Text('Handaan'),
              actions: const [AppDrawerMenuButton()],
            ),
            endDrawer: AppNavigationDrawer(
              roleLabel: 'Super Admin',
              displayName: 'Super Admin',
              email: 'superadmin@handaan.local',
              onSignOut: () {},
              items: [
                AppDrawerItem(
                  id: 'admin_portal',
                  label: 'Admin Portal',
                  children: [
                    AppDrawerItem(
                      id: 'super_administrators',
                      label: 'System Administrator Account Management',
                      onTap: () =>
                          selectedSection = SuperAdminSection.administrators,
                    ),
                    AppDrawerItem(
                      id: 'super_soft_deleted',
                      label: 'Soft-Deleted Account',
                      onTap: () =>
                          selectedSection = SuperAdminSection.softDeleted,
                    ),
                    AppDrawerItem(
                      id: 'super_audit',
                      label: 'Audit Trail',
                      onTap: () =>
                          selectedSection = SuperAdminSection.auditTrail,
                    ),
                  ],
                ),
                AppDrawerItem(
                  id: 'profile',
                  label: 'Profile',
                  onTap: () => openedProfile = true,
                ),
                AppDrawerItem(
                  id: 'transaction_history',
                  label: 'Transaction History',
                  onTap: () => openedHistory = true,
                ),
                AppDrawerItem(
                  id: 'settings',
                  label: 'Settings',
                  onTap: () => openedSettings = true,
                ),
              ],
            ),
          ),
        ),
      );

      // Hamburger is positioned on the right half of the header.
      final menuButton = find.byIcon(Icons.menu);
      expect(tester.getTopLeft(menuButton).dx, greaterThan(300));

      await tester.tap(menuButton);
      await tester.pumpAndSettle();

      // Top-level items visible, Admin Portal sub-items initially collapsed.
      expect(find.text('Admin Portal'), findsOneWidget);
      expect(find.text('Profile'), findsOneWidget);
      expect(find.text('Transaction History'), findsOneWidget);
      expect(find.text('Settings'), findsOneWidget);
      expect(
        find.text('System Administrator Account Management'),
        findsNothing,
      );
      // Each visible top-level item shows a '>' chevron icon on the left.
      expect(find.byIcon(Icons.chevron_right_rounded), findsNWidgets(4));

      // Expand Admin Portal
      await tester.tap(find.text('Admin Portal'));
      await tester.pumpAndSettle();

      expect(
        find.text('System Administrator Account Management'),
        findsOneWidget,
      );
      expect(find.text('Soft-Deleted Account'), findsOneWidget);
      expect(find.text('Audit Trail'), findsOneWidget);
      expect(find.byIcon(Icons.chevron_right_rounded), findsNWidgets(7));

      // Tap leaf item closes drawer and invokes callback.
      await tester.tap(find.text('Soft-Deleted Account'));
      await tester.pumpAndSettle();
      expect(selectedSection, SuperAdminSection.softDeleted);
      expect(find.text('Admin Portal'), findsNothing);

      // Verify remaining top-level leaf callbacks.
      await tester.tap(menuButton);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Profile'));
      await tester.pumpAndSettle();
      expect(openedProfile, isTrue);

      await tester.tap(menuButton);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Transaction History'));
      await tester.pumpAndSettle();
      expect(openedHistory, isTrue);

      await tester.tap(menuButton);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Settings'));
      await tester.pumpAndSettle();
      expect(openedSettings, isTrue);
    });

    testWidgets(
        'System Admin uses the same right-side tree drawer and role menu',
        (WidgetTester tester) async {
      tester.view.physicalSize = const Size(420, 840);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      const sysAdmin = AdminAccount(
        uid: 'sys-uid-1',
        firstName: 'System',
        surname: 'Admin',
        email: 'admin@handaan.local',
        role: AdminRole.systemAdmin,
        status: AdminStatus.active,
        permissions: ['review_verifications', 'review_vendor_applications'],
      );

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: const Scaffold(
            appBar: AdminAppBar(
              title: 'Admin Dashboard',
              role: AdminRole.systemAdmin,
            ),
            endDrawer: AdminNavigationDrawer(
              admin: sysAdmin,
              currentRoute: 'admin_dashboard',
            ),
          ),
        ),
      );

      final menuButton = find.byIcon(Icons.menu);
      expect(menuButton, findsOneWidget);
      expect(tester.getTopLeft(menuButton).dx, greaterThan(300));

      await tester.tap(menuButton);
      await tester.pumpAndSettle();

      expect(find.text('Admin Portal'), findsOneWidget);
      expect(find.text('Admin Dashboard'), findsWidgets);
      expect(find.text('Customer Verifications'), findsOneWidget);
      expect(find.text('Vendor Applications'), findsOneWidget);
      expect(find.text('Profile'), findsOneWidget);
      expect(find.text('Transaction History'), findsOneWidget);
      expect(find.text('Settings'), findsOneWidget);
    });

    testWidgets(
        'SuperAdminShellScreen places hamburger on right and switches sections via endDrawer',
        (WidgetTester tester) async {
      tester.view.physicalSize = const Size(420, 840);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      const superAdmin = AdminAccount(
        uid: 'super-uid-1',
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
          home: const SuperAdminShellScreen(adminOverride: superAdmin),
        ),
      );
      await tester.pump();

      final menuButton = find.byIcon(Icons.menu);
      expect(menuButton, findsOneWidget);
      expect(tester.getTopLeft(menuButton).dx, greaterThan(300));

      await tester.tap(menuButton);
      await tester.pumpAndSettle();

      expect(find.text('Admin Portal'), findsOneWidget);
      expect(find.text('Audit Trail'), findsOneWidget);

      await tester.tap(find.text('Audit Trail'));
      await tester.pumpAndSettle();

      // Drawer closed and Audit Trail screen became active.
      expect(find.text('System-Wide Audit Trail'), findsOneWidget);
    });
  });
}
