import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/handaan_logo.dart';
import '../models/super_admin_section.dart';

/// Collapsible, icon-only-capable sidebar for the Super Admin console.
///
/// It intentionally exposes only the three permitted sections. Sign-out and
/// account information live in the top bar, not in the navigation list.
class SuperAdminSidebar extends StatelessWidget {
  const SuperAdminSidebar({
    super.key,
    required this.selected,
    required this.collapsed,
    required this.onSelect,
    required this.onToggleCollapse,
    this.showCollapseToggle = true,
  });

  final SuperAdminSection selected;
  final bool collapsed;
  final ValueChanged<SuperAdminSection> onSelect;
  final VoidCallback onToggleCollapse;
  final bool showCollapseToggle;

  @override
  Widget build(BuildContext context) {
    return AnimatedContainer(
      duration: const Duration(milliseconds: 180),
      curve: Curves.easeOutCubic,
      width: collapsed ? 78 : 272,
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
          right: BorderSide(color: Colors.white.withValues(alpha: 0.14)),
        ),
      ),
      child: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: EdgeInsets.fromLTRB(
                collapsed ? 14 : 18,
                18,
                collapsed ? 14 : 10,
                14,
              ),
              child: Row(
                children: [
                  const HandaanLogo(size: 40, onDarkSurface: true),
                  if (!collapsed) ...[
                    const SizedBox(width: 12),
                    const Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Handaan',
                            style: TextStyle(
                              color: Colors.white,
                              fontSize: 17,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 0.2,
                            ),
                          ),
                          SizedBox(height: 1),
                          Text(
                            'Super Admin Console',
                            style: TextStyle(
                              color: Color(0xFFB7D8C4),
                              fontSize: 11.5,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  if (showCollapseToggle)
                    IconButton(
                      tooltip: collapsed
                          ? 'Expand sidebar'
                          : 'Collapse sidebar',
                      onPressed: onToggleCollapse,
                      icon: Icon(
                        collapsed
                            ? Icons.chevron_right_rounded
                            : Icons.chevron_left_rounded,
                        color: Colors.white70,
                      ),
                    ),
                ],
              ),
            ),
            Divider(color: Colors.white.withValues(alpha: 0.12), height: 1),
            Expanded(
              child: ListView(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 14,
                ),
                children: [
                  if (!collapsed)
                    const Padding(
                      padding: EdgeInsets.fromLTRB(10, 0, 10, 10),
                      child: Text(
                        'ADMINISTRATION',
                        style: TextStyle(
                          color: Color(0xFF9CC9AD),
                          fontSize: 10.5,
                          fontWeight: FontWeight.w700,
                          letterSpacing: 1.1,
                        ),
                      ),
                    ),
                  for (final section in SuperAdminSection.values)
                    _SidebarTile(
                      section: section,
                      collapsed: collapsed,
                      selected: section == selected,
                      onTap: () => onSelect(section),
                    ),
                ],
              ),
            ),
            if (!collapsed)
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 18),
                child: Row(
                  children: [
                    const Icon(
                      Icons.shield_outlined,
                      size: 14,
                      color: Color(0xFF9CC9AD),
                    ),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        'Privileged access · backend enforced',
                        style: TextStyle(
                          color: Colors.white.withValues(alpha: 0.62),
                          fontSize: 10.5,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _SidebarTile extends StatelessWidget {
  const _SidebarTile({
    required this.section,
    required this.collapsed,
    required this.selected,
    required this.onTap,
  });

  final SuperAdminSection section;
  final bool collapsed;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final tile = InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        margin: const EdgeInsets.only(bottom: 6),
        padding: EdgeInsets.symmetric(
          horizontal: collapsed ? 0 : 12,
          vertical: 12,
        ),
        decoration: BoxDecoration(
          color: selected
              ? Colors.white.withValues(alpha: 0.15)
              : Colors.transparent,
          borderRadius: BorderRadius.circular(10),
          border: Border.all(
            color: selected
                ? Colors.white.withValues(alpha: 0.16)
                : Colors.transparent,
          ),
        ),
        child: Row(
          mainAxisAlignment: collapsed
              ? MainAxisAlignment.center
              : MainAxisAlignment.start,
          children: [
            Icon(
              section.icon,
              size: 21,
              color: selected ? Colors.white : const Color(0xFFB7D8C4),
            ),
            if (!collapsed) ...[
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  section.title,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    color: selected ? Colors.white : const Color(0xFFE2F0E7),
                    fontSize: 12.5,
                    height: 1.25,
                    fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
    );

    if (!collapsed) return tile;
    return Tooltip(message: section.title, child: tile);
  }
}
