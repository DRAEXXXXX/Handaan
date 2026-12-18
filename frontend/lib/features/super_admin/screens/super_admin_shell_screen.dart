import 'package:flutter/material.dart';

import '../../../core/navigation/account_destination_resolver.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../../admin/models/admin_model.dart';
import '../models/audit_trail_model.dart';
import '../models/super_admin_section.dart';
import '../screens/audit_trail_screen.dart';
import '../screens/soft_deleted_accounts_screen.dart';
import '../screens/super_admin_overview_screen.dart';
import '../screens/super_admin_support_inbox_screen.dart';
import '../screens/super_admin_transactions_screen.dart';
import '../screens/system_administrators_screen.dart';
import '../widgets/super_admin_badge.dart';
import '../widgets/super_admin_sidebar.dart';

/// Super Admin console shell providing the collapsible three-section sidebar on
/// wide screens and a right-side slide-out `endDrawer` tree menu on all sizes.
class SuperAdminShellScreen extends StatefulWidget {
  const SuperAdminShellScreen({
    super.key,
    this.initialSection = SuperAdminSection.administrators,
    this.initialAuditFilter = const AuditTrailFilter(),
    this.adminOverride,
  });

  final SuperAdminSection initialSection;
  final AuditTrailFilter initialAuditFilter;

  /// Optional override used by widget tests without initializing Firebase.
  final AdminAccount? adminOverride;

  @override
  State<SuperAdminShellScreen> createState() => _SuperAdminShellScreenState();
}

class _SuperAdminShellScreenState extends State<SuperAdminShellScreen> {
  SuperAdminSection _section = SuperAdminSection.administrators;
  late AuditTrailFilter _auditFilter = widget.initialAuditFilter;
  final Set<SuperAdminSection> _visitedSections = <SuperAdminSection>{};
  Key _auditKey = UniqueKey();
  bool _collapsed = false;

  @override
  void initState() {
    super.initState();
    _section = widget.initialSection;
    _visitedSections.add(_section);
  }

  void _selectSection(SuperAdminSection section) {
    setState(() {
      _section = section;
      _visitedSections.add(section);
      if (section == SuperAdminSection.auditTrail) {
        // Selecting Audit Trail from the navigation always starts a fresh query.
        _auditFilter = const AuditTrailFilter();
        _auditKey = UniqueKey();
      }
    });
  }

  void _openRelatedAudit(AuditTrailFilter filter) {
    setState(() {
      _section = SuperAdminSection.auditTrail;
      _visitedSections.add(SuperAdminSection.auditTrail);
      _auditFilter = filter;
      _auditKey = UniqueKey();
    });
  }

  Future<void> _signOut() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Sign Out?'),
        content: const Text(
          'End your active Super Admin session and return to Sign In?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(minimumSize: const Size(100, 40)),
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Sign Out'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    await AccountDestinationResolver.signOutToSignIn(context);
  }

  String get _activeDrawerItemId => switch (_section) {
    SuperAdminSection.overview => 'super_overview',
    SuperAdminSection.administrators => 'super_administrators',
    SuperAdminSection.softDeleted => 'super_soft_deleted',
    SuperAdminSection.auditTrail => 'super_audit',
    SuperAdminSection.transactions => 'super_transactions',
    SuperAdminSection.supportInbox => 'super_support_inbox',
  };

  Widget _buildRightDrawer(AdminAccount admin) {
    return buildRoleNavigationDrawer(
      context,
      activeItemId: _activeDrawerItemId,
      onSelectSuperAdminSection: _selectSection,
      onSignOut: _signOut,
      adminOverride: admin,
    );
  }

  Widget _content() {
    return IndexedStack(
      index: _section.index,
      children: [
        if (_visitedSections.contains(SuperAdminSection.overview))
          const SuperAdminOverviewScreen()
        else
          const SizedBox.shrink(),
        if (_visitedSections.contains(SuperAdminSection.administrators))
          const SystemAdministratorsScreen()
        else
          const SizedBox.shrink(),
        if (_visitedSections.contains(SuperAdminSection.softDeleted))
          SoftDeletedAccountsScreen(onOpenAudit: _openRelatedAudit)
        else
          const SizedBox.shrink(),
        if (_visitedSections.contains(SuperAdminSection.auditTrail))
          AuditTrailScreen(
            key: _auditKey,
            initialFilter: _auditFilter,
          )
        else
          const SizedBox.shrink(),
        if (_visitedSections.contains(SuperAdminSection.transactions))
          const SuperAdminTransactionsScreen()
        else
          const SizedBox.shrink(),
        if (_visitedSections.contains(SuperAdminSection.supportInbox))
          const SuperAdminSupportInboxScreen()
        else
          const SizedBox.shrink(),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final admin = widget.adminOverride ?? AppSession.instance.currentAdmin;
    if (admin == null || !admin.isSuperAdmin) {
      return Scaffold(
        appBar: AppBar(title: const Text('Access Denied')),
        body: const Center(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: Text(
              'Super Admin privileges are required to view this module.',
              textAlign: TextAlign.center,
            ),
          ),
        ),
      );
    }

    final wide = MediaQuery.sizeOf(context).width >= 900;
    final sidebar = SuperAdminSidebar(
      selected: _section,
      collapsed: wide ? _collapsed : false,
      onSelect: _selectSection,
      onToggleCollapse: () => setState(() => _collapsed = !_collapsed),
      showCollapseToggle: wide,
    );

    if (!wide) {
      return Scaffold(
        appBar: AppBar(
          automaticallyImplyLeading: Navigator.of(context).canPop(),
          title: Text(_section.shortTitle),
          actions: [
            const SuperAdminBadge(
              label: 'Super Admin',
              tone: SuperAdminBadgeTone.info,
              icon: Icons.shield_outlined,
            ),
            const AppDrawerMenuButton(),
            const SizedBox(width: 4),
          ],
        ),
        endDrawer: _buildRightDrawer(admin),
        body: GlassBackdrop(child: _content()),
      );
    }

    return Scaffold(
      endDrawer: _buildRightDrawer(admin),
      body: Row(
        children: [
          sidebar,
          const VerticalDivider(width: 1),
          Expanded(
            child: Column(
              children: [
                Builder(
                  builder: (headerContext) => _TopBar(
                    section: _section,
                    adminName: admin.fullName.isNotEmpty
                        ? admin.fullName
                        : 'Administrator',
                    adminEmail: admin.email,
                    onSignOut: _signOut,
                    onOpenMenu: () => Scaffold.of(headerContext).openEndDrawer(),
                  ),
                ),
                Expanded(
                  child: GlassBackdrop(child: _content()),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _TopBar extends StatelessWidget {
  const _TopBar({
    required this.section,
    required this.adminName,
    required this.adminEmail,
    required this.onSignOut,
    required this.onOpenMenu,
  });

  final SuperAdminSection section;
  final String adminName;
  final String adminEmail;
  final VoidCallback onSignOut;
  final VoidCallback onOpenMenu;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      decoration: const BoxDecoration(
        color: AppColors.surface,
        border: Border(bottom: BorderSide(color: AppColors.border)),
      ),
      child: Row(
        children: [
          Container(
            width: 38,
            height: 38,
            decoration: BoxDecoration(
              color: AppColors.primaryLight,
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(section.icon, size: 20, color: AppColors.primary),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  section.title,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w800,
                    color: AppColors.textPrimary,
                    letterSpacing: -0.1,
                  ),
                ),
                const SizedBox(height: 1),
                const Text(
                  'Handaan administration · backend-authorized',
                  style: TextStyle(fontSize: 11.5, color: AppColors.textMuted),
                ),
              ],
            ),
          ),
          const SizedBox(width: 12),
          const SuperAdminBadge(
            label: 'Super Admin',
            tone: SuperAdminBadgeTone.info,
            icon: Icons.shield_outlined,
          ),
          const SizedBox(width: 16),
          Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(
                adminName,
                style: const TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  color: AppColors.textPrimary,
                ),
              ),
              Text(
                adminEmail,
                style: const TextStyle(
                  fontSize: 11,
                  color: AppColors.textMuted,
                ),
              ),
            ],
          ),
          const SizedBox(width: 8),
          IconButton(
            tooltip: 'Sign out',
            onPressed: onSignOut,
            icon: const Icon(Icons.logout_rounded, color: AppColors.error),
          ),
          IconButton(
            tooltip: 'Menu',
            onPressed: onOpenMenu,
            icon: const Icon(Icons.menu, color: AppColors.textPrimary),
          ),
        ],
      ),
    );
  }
}
