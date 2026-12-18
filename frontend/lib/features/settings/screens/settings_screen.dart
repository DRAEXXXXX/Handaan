import 'package:flutter/material.dart';

import '../../../core/navigation/account_destination_resolver.dart';
import '../../../core/services/firestore_service.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../notifications/services/notification_repository.dart';
import '../../profile/screens/verify_account_screen.dart';
import '../../vendor_application/screens/vendor_applicant_dashboard_screen.dart';
import '../../vendor_application/screens/vendor_application_screen.dart';
import '../../vendor_application/screens/vendor_dashboard_screen.dart';

/// App settings screen with preferences and the "Be A Vendor Application"
/// entry point (gated by authenticated + verified customer status).
class SettingsScreen extends StatefulWidget {
  const SettingsScreen({
    super.key,
    this.firestoreService,
    this.notificationRepository,
  });

  final FirestoreService? firestoreService;
  final NotificationRepository? notificationRepository;

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final FirestoreService _firestore =
      widget.firestoreService ?? FirestoreService();
  late final NotificationRepository _notifications =
      widget.notificationRepository ?? LiveNotificationRepository();

  bool _pushNotifications = true;
  bool _savingConsent = false;
  bool _savingPushPref = false;

  @override
  void initState() {
    super.initState();
    _loadNotificationPreference();
  }

  Future<void> _loadNotificationPreference() async {
    if (!AppSession.instance.isAuthenticated) return;
    try {
      final prefs = await _notifications.getPreferences();
      if (!mounted) return;
      setState(() => _pushNotifications = prefs.pushEnabled);
    } catch (_) {
      // Keep default preference if offline or unconfigured.
    }
  }

  Future<void> _togglePushNotifications(bool value) async {
    if (_savingPushPref) return;
    setState(() {
      _pushNotifications = value;
      _savingPushPref = true;
    });
    if (!AppSession.instance.isAuthenticated) {
      setState(() => _savingPushPref = false);
      return;
    }
    try {
      final updated = await _notifications.updatePreferences(
        pushEnabled: value,
      );
      if (!mounted) return;
      setState(() {
        _pushNotifications = updated.pushEnabled;
        _savingPushPref = false;
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _pushNotifications = !value;
        _savingPushPref = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Unable to update push preference: $err')),
      );
    }
  }

  Future<void> _togglePromotionalEmails(
    BuildContext context,
    AppSession session,
    bool value,
  ) async {
    final uid = session.firebaseUser?.uid;
    if (uid == null || _savingConsent) return;
    setState(() => _savingConsent = true);
    try {
      await _firestore.updateCustomerProfile(
        uid,
        advertisementConsent: value,
      );
      await session.refreshAccountRecords();
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            value
                ? 'Promotional email consent enabled.'
                : 'Promotional email consent turned off.',
          ),
        ),
      );
    } catch (e) {
      if (!context.mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Unable to update preference: $e')),
      );
    } finally {
      if (mounted) setState(() => _savingConsent = false);
    }
  }

  void _onVendorApplicationTap(BuildContext context, AppSession session) {
    if (session.isApprovedVendor) {
      Navigator.of(context).push(
        MaterialPageRoute(builder: (_) => const VendorDashboardScreen()),
      );
      return;
    }

    if (AccountDestinationResolver.isVendorApplicant(session)) {
      Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => const VendorApplicantDashboardScreen(),
        ),
      );
      return;
    }

    if (!session.canAccessVendorApplication) {
      showDialog<void>(
        context: context,
        builder: (context) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: const Text('Account Verification Required'),
          content: const Text(
            'You must have a verified customer account before applying to become a vendor on Handaan.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(),
              child: const Text('Close'),
            ),
            ElevatedButton(
              style: ElevatedButton.styleFrom(minimumSize: const Size(120, 42)),
              onPressed: () {
                Navigator.of(context).pop();
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (_) => const VerifyAccountScreen(),
                  ),
                );
              },
              child: const Text('Verify Account'),
            ),
          ],
        ),
      );
      return;
    }

    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => const VendorApplicationScreen(),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: AppSession.instance,
      builder: (context, _) {
        final session = AppSession.instance;
        final user = session.currentUser;
        final vendorApp = session.currentVendorApplication;
        final marketingOptIn = user?.marketingOptIn ?? false;

        return Scaffold(
          appBar: AppBar(
            title: const Text('Settings'),
            actions: const [AppDrawerMenuButton()],
          ),
          endDrawer: buildRoleNavigationDrawer(
            context,
            activeItemId: 'settings',
          ),
          body: ListView(
            padding: const EdgeInsets.all(20),
            children: [
              Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 540),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Preferences',
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: AppColors.textMuted,
                        ),
                      ),
                      const SizedBox(height: 8),
                      Card(
                        child: Column(
                          children: [
                            SwitchListTile(
                              title: const Text(
                                'Push Notifications',
                                style: TextStyle(
                                  fontSize: 15,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                              subtitle: Text(
                                session.isAuthenticated
                                    ? 'Receive push alerts for messages, bookings & reviews'
                                    : 'Session alert preference (stored on this device)',
                                style: const TextStyle(fontSize: 12.5),
                              ),
                              activeThumbColor: AppColors.primary,
                              value: _pushNotifications,
                              onChanged: _savingPushPref
                                  ? null
                                  : _togglePushNotifications,
                            ),
                            const Divider(),
                            SwitchListTile(
                              title: const Text(
                                'Promotional Emails',
                                style: TextStyle(
                                  fontSize: 15,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                              subtitle: Text(
                                session.isAuthenticated
                                    ? 'Seasonal vendor spotlights and event guides (synced to profile)'
                                    : 'Sign in to manage promotional email consent',
                                style: const TextStyle(fontSize: 12.5),
                              ),
                              activeThumbColor: AppColors.primary,
                              value: marketingOptIn,
                              onChanged: (session.isAuthenticated &&
                                      !_savingConsent)
                                  ? (val) => _togglePromotionalEmails(
                                      context,
                                      session,
                                      val,
                                    )
                                  : null,
                            ),
                          ],
                        ),
                      ),
                      if (session.isAuthenticated && !session.isAdmin) ...[
                        const SizedBox(height: 22),
                        const Text(
                          'Partner With Us',
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textMuted,
                          ),
                        ),
                        const SizedBox(height: 8),
                        Card(
                          child: ListTile(
                            contentPadding: const EdgeInsets.symmetric(
                              horizontal: 16,
                              vertical: 6,
                            ),
                            leading: Container(
                              padding: const EdgeInsets.all(10),
                              decoration: BoxDecoration(
                                color: AppColors.accentLight,
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: const Icon(
                                Icons.storefront_outlined,
                                color: AppColors.primary,
                              ),
                            ),
                            title: Text(
                              session.isApprovedVendor
                                  ? 'Vendor Dashboard'
                                  : AccountDestinationResolver
                                        .isVendorApplicant(session)
                                  ? 'Vendor Application Status'
                                  : 'Be A Vendor Application',
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                                color: AppColors.textPrimary,
                              ),
                            ),
                            subtitle: Text(
                              vendorApp != null
                                  ? 'Application status: ${vendorApp.status.label}'
                                  : session.canAccessVendorApplication
                                      ? 'Apply to list your event services on Handaan'
                                      : 'Requires verified customer account',
                              style: const TextStyle(fontSize: 12.5),
                            ),
                            trailing: const Icon(Icons.chevron_right_rounded),
                            onTap: () =>
                                _onVendorApplicationTap(context, session),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}
