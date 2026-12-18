import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';
import 'handaan_logo.dart';

/// Declarative node for the shared right-side collapsible tree drawer.
class AppDrawerItem {
  const AppDrawerItem({
    required this.id,
    required this.label,
    this.onTap,
    this.children = const <AppDrawerItem>[],
    this.initiallyExpanded = false,
  });

  final String id;
  final String label;
  final VoidCallback? onTap;
  final List<AppDrawerItem> children;
  final bool initiallyExpanded;

  bool get hasChildren => children.isNotEmpty;
}

/// Standardized trailing 3-line hamburger trigger for opening [Scaffold.endDrawer].
class AppDrawerMenuButton extends StatelessWidget {
  const AppDrawerMenuButton({
    super.key,
    this.onPressed,
    this.color = AppColors.textPrimary,
    this.tooltip = 'Menu',
  });

  final VoidCallback? onPressed;
  final Color color;
  final String tooltip;

  @override
  Widget build(BuildContext context) {
    return Builder(
      builder: (buttonContext) => IconButton(
        icon: Icon(Icons.menu, color: color),
        tooltip: tooltip,
        onPressed:
            onPressed ?? () => Scaffold.maybeOf(buttonContext)?.openEndDrawer(),
      ),
    );
  }
}

/// Shared right-side slide-out navigation drawer used consistently across all
/// Handaan user roles (`Super Admin`, `System Admin`, `Vendor`, `Customer`, `Guest`).
class AppNavigationDrawer extends StatefulWidget {
  const AppNavigationDrawer({
    super.key,
    required this.items,
    required this.roleLabel,
    this.displayName,
    this.email,
    this.activeItemId,
    this.onSignOut,
    this.signOutLabel = 'Sign Out',
  });

  final List<AppDrawerItem> items;
  final String roleLabel;
  final String? displayName;
  final String? email;
  final String? activeItemId;
  final VoidCallback? onSignOut;
  final String signOutLabel;

  @override
  State<AppNavigationDrawer> createState() => _AppNavigationDrawerState();
}

class _AppNavigationDrawerState extends State<AppNavigationDrawer> {
  final Set<String> _expandedIds = <String>{};

  @override
  void initState() {
    super.initState();
    _syncInitialExpansion();
  }

  @override
  void didUpdateWidget(covariant AppNavigationDrawer oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.activeItemId != widget.activeItemId) {
      _syncInitialExpansion();
    }
  }

  void _syncInitialExpansion() {
    for (final item in widget.items) {
      if (!item.hasChildren) continue;
      final containsActive = item.children.any(
        (child) => child.id == widget.activeItemId,
      );
      if (item.initiallyExpanded || containsActive) {
        _expandedIds.add(item.id);
      }
    }
  }

  void _toggleGroup(String id) {
    setState(() {
      if (_expandedIds.contains(id)) {
        _expandedIds.remove(id);
      } else {
        _expandedIds.add(id);
      }
    });
  }

  void _closeAndRun(VoidCallback? callback) {
    Navigator.of(context).pop();
    callback?.call();
  }

  @override
  Widget build(BuildContext context) {
    return Drawer(
      width: 304,
      backgroundColor: Colors.transparent,
      elevation: 0,
      child: Container(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              AppColors.primary.withValues(alpha: 0.96),
              const Color(0xFF143528).withValues(alpha: 0.98),
            ],
          ),
          border: Border(
            left: BorderSide(color: Colors.white.withValues(alpha: 0.16)),
          ),
        ),
        child: SafeArea(
        child: Column(
          children: [
            _DrawerHeader(
              displayName: widget.displayName,
              email: widget.email,
              roleLabel: widget.roleLabel,
              onClose: () => Navigator.of(context).pop(),
            ),
            Divider(color: Colors.white.withValues(alpha: 0.14), height: 1),
            Expanded(
              child: ListView(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 14,
                ),
                children: [
                  for (final item in widget.items)
                    _buildNode(item),
                ],
              ),
            ),
            if (widget.onSignOut != null) ...[
              Divider(color: Colors.white.withValues(alpha: 0.14), height: 1),
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 10, 12, 14),
                child: SizedBox(
                  width: double.infinity,
                  child: TextButton.icon(
                    onPressed: () => _closeAndRun(widget.onSignOut),
                    style: TextButton.styleFrom(
                      foregroundColor: const Color(0xFFFFD6D6),
                      backgroundColor: Colors.white.withValues(alpha: 0.08),
                      padding: const EdgeInsets.symmetric(
                        horizontal: 14,
                        vertical: 12,
                      ),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(10),
                      ),
                    ),
                    icon: const Icon(Icons.logout_rounded, size: 18),
                    label: Text(
                      widget.signOutLabel,
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
      ),
    );
  }

  Widget _buildNode(AppDrawerItem item) {
    if (!item.hasChildren) {
      return _TreeMenuTile(
        label: item.label,
        selected: item.id == widget.activeItemId,
        onTap: () => _closeAndRun(item.onTap),
      );
    }

    final expanded = _expandedIds.contains(item.id);
    final childSelected = item.children.any(
      (child) => child.id == widget.activeItemId,
    );

    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        _TreeMenuTile(
          label: item.label,
          hasChildren: true,
          expanded: expanded,
          selected: childSelected,
          onTap: () => _toggleGroup(item.id),
        ),
        AnimatedSize(
          duration: const Duration(milliseconds: 180),
          curve: Curves.easeOutCubic,
          child: expanded
              ? Padding(
                  padding: const EdgeInsets.only(left: 16, bottom: 4),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      for (final child in item.children)
                        _TreeMenuTile(
                          label: child.label,
                          isChild: true,
                          selected: child.id == widget.activeItemId,
                          onTap: () => _closeAndRun(child.onTap),
                        ),
                    ],
                  ),
                )
              : const SizedBox.shrink(),
        ),
      ],
    );
  }
}

class _DrawerHeader extends StatelessWidget {
  const _DrawerHeader({
    required this.displayName,
    required this.email,
    required this.roleLabel,
    required this.onClose,
  });

  final String? displayName;
  final String? email;
  final String roleLabel;
  final VoidCallback onClose;

  @override
  Widget build(BuildContext context) {
    final title = displayName?.isNotEmpty == true
        ? displayName!
        : 'Handaan';

    return Padding(
      padding: const EdgeInsets.fromLTRB(18, 16, 10, 16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const HandaanLogo(size: 40, onDarkSurface: true),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 15.5,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                if (email != null && email!.isNotEmpty) ...[
                  const SizedBox(height: 2),
                  Text(
                    email!,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: Color(0xFFB7D8C4),
                      fontSize: 11.5,
                    ),
                  ),
                ],
                const SizedBox(height: 6),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 2.5,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Text(
                    roleLabel,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 10.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
          ),
          IconButton(
            tooltip: 'Close menu',
            onPressed: onClose,
            icon: const Icon(Icons.close_rounded, color: Colors.white70),
          ),
        ],
      ),
    );
  }
}

class _TreeMenuTile extends StatelessWidget {
  const _TreeMenuTile({
    required this.label,
    required this.onTap,
    this.hasChildren = false,
    this.expanded = false,
    this.isChild = false,
    this.selected = false,
  });

  final String label;
  final VoidCallback onTap;
  final bool hasChildren;
  final bool expanded;
  final bool isChild;
  final bool selected;

  @override
  Widget build(BuildContext context) {
    final highlight = selected && !hasChildren;
    final parentActive = selected && hasChildren;

    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(10),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 150),
          padding: EdgeInsets.symmetric(
            horizontal: isChild ? 10 : 12,
            vertical: isChild ? 10 : 12,
          ),
          decoration: BoxDecoration(
            color: highlight
                ? Colors.white.withValues(alpha: 0.18)
                : parentActive
                ? Colors.white.withValues(alpha: 0.08)
                : Colors.transparent,
            borderRadius: BorderRadius.circular(10),
            border: Border.all(
              color: highlight
                  ? Colors.white.withValues(alpha: 0.22)
                  : Colors.transparent,
            ),
          ),
          child: Row(
            children: [
              AnimatedRotation(
                turns: (hasChildren && expanded) ? 0.25 : 0.0,
                duration: const Duration(milliseconds: 180),
                curve: Curves.easeOutCubic,
                child: Icon(
                  Icons.chevron_right_rounded,
                  size: isChild ? 18 : 20,
                  color: (highlight || parentActive)
                      ? Colors.white
                      : const Color(0xFFB7D8C4),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  label,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    color: (highlight || parentActive)
                        ? Colors.white
                        : const Color(0xFFE2F0E7),
                    fontSize: isChild ? 12.5 : 13.5,
                    height: 1.25,
                    fontWeight: (highlight || parentActive)
                        ? FontWeight.w700
                        : FontWeight.w500,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
