import 'package:flutter/material.dart';

import '../../../core/navigation/account_destination_resolver.dart';
import '../../../core/preview/preview_marketplace_repository.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../../auth/screens/sign_in_screen.dart';
import '../../auth/screens/sign_up_screen.dart';
import '../../marketplace/screens/event_plan_preview_view.dart';
import '../../marketplace/screens/marketplace_explore_view.dart';
import '../widgets/dashboard_app_bar.dart';
import '../widgets/guest_auth_sheet.dart';

/// Main mobile-first marketplace dashboard accessible to guests and all
/// authenticated Handaan roles, using a shared right-side `endDrawer` and
/// bottom navigation across Explore, AI Finder, and Event Plan Preview.
class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key, this.initialTabIndex = 0});

  final int initialTabIndex;

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  late int _selectedTabIndex = widget.initialTabIndex.clamp(0, 1);
  bool _guestSheetDismissed = false;

  void _openSignUp() {
    Navigator.of(context).push(
      MaterialPageRoute(builder: (_) => const SignUpScreen()),
    );
  }

  void _openSignIn() {
    Navigator.of(context).push(
      MaterialPageRoute(builder: (_) => const SignInScreen()),
    );
  }

  Future<void> _signOut() async {
    await AccountDestinationResolver.signOutToSignIn(context);
  }

  String get _activeDrawerItemId => switch (_selectedTabIndex) {
    1 => 'event_plan',
    _ => 'dashboard',
  };

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: AppSession.instance,
      builder: (context, _) {
        final session = AppSession.instance;
        final showGuestSheet =
            !session.isAuthenticated && !_guestSheetDismissed;
        final bottomPadding = showGuestSheet ? 128.0 : 24.0;

        return Scaffold(
          appBar: DashboardAppBar(isAuthenticated: session.isAuthenticated),
          endDrawer: buildRoleNavigationDrawer(
            context,
            activeItemId: _activeDrawerItemId,
            onSignOut: _signOut,
          ),
          bottomSheet: showGuestSheet
              ? GuestAuthSheet(
                  onSignUpTap: _openSignUp,
                  onSignInTap: _openSignIn,
                  onDismiss: () {
                    setState(() => _guestSheetDismissed = true);
                  },
                )
              : null,
          bottomNavigationBar: ListenableBuilder(
            listenable: PreviewDiscoveryStore.instance,
            builder: (context, _) {
              final shortlistCount =
                  PreviewDiscoveryStore.instance.shortlistedServiceIds.length +
                  PreviewDiscoveryStore.instance.shortlistedVendorIds.length;
              return GlassBottomNavContainer(
                child: NavigationBar(
                  selectedIndex: _selectedTabIndex,
                  backgroundColor: Colors.transparent,
                  indicatorColor: AppColors.primaryLight,
                  onDestinationSelected: (index) {
                    setState(() => _selectedTabIndex = index);
                  },
                  destinations: [
                    const NavigationDestination(
                      icon: Icon(Icons.storefront_outlined),
                      selectedIcon: Icon(
                        Icons.storefront_rounded,
                        color: AppColors.primary,
                      ),
                      label: 'Explore',
                    ),
                    NavigationDestination(
                      icon: Badge(
                        isLabelVisible: shortlistCount > 0,
                        label: Text('$shortlistCount'),
                        child: const Icon(Icons.event_note_outlined),
                      ),
                      selectedIcon: Badge(
                        isLabelVisible: shortlistCount > 0,
                        label: Text('$shortlistCount'),
                        child: const Icon(
                          Icons.event_note_rounded,
                          color: AppColors.primary,
                        ),
                      ),
                      label: 'Event Plan',
                    ),
                  ],
                ),
              );
            },
          ),
          body: GlassBackdrop(
            child: SafeArea(
              child: IndexedStack(
              index: _selectedTabIndex,
              children: [
                MarketplaceExploreView(
                  bottomPadding: bottomPadding,
                  onShowGuestSheet: !session.isAuthenticated
                      ? () => setState(() => _guestSheetDismissed = false)
                      : null,
                ),
                EventPlanPreviewView(
                  bottomPadding: bottomPadding,
                  onBrowseServices: () {
                    setState(() => _selectedTabIndex = 0);
                  },
                ),
              ],
            ),
            ),
          ),
        );
      },
    );
  }
}
