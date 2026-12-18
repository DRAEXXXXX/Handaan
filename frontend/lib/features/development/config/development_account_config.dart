import 'package:flutter/foundation.dart' show kReleaseMode;
import 'package:flutter/material.dart';

import '../../../core/navigation/account_destination_resolver.dart';
import '../../../core/theme/app_theme.dart';

/// The six seeded development account tiers supported by the switcher.
enum DevelopmentAccountType {
  superAdmin,
  systemAdmin,
  customer,
  verifiedCustomer,
  vendorApplicant,
  approvedVendor,
}

/// Immutable descriptor for a single local development account option.
///
/// Passwords are never hardcoded in source files; they are supplied at compile
/// time via `--dart-define-from-file=config/dev_accounts.json` in local dev
/// runs only.
class DevelopmentAccountOption {
  const DevelopmentAccountOption({
    required this.type,
    required this.label,
    required this.description,
    required this.icon,
    required this.accentColor,
    required this.backgroundColor,
    required this.identifier,
    required this.password,
    required this.expectedDestination,
  });

  final DevelopmentAccountType type;
  final String label;
  final String description;
  final IconData icon;
  final Color accentColor;
  final Color backgroundColor;
  final String identifier;
  final String password;
  final AccountDestinationType expectedDestination;

  static const String _placeholderPrefix = '<REPLACE_WITH_';

  /// True only when a non-placeholder local credential pair has been supplied.
  bool get hasCredentials =>
      identifier.trim().isNotEmpty &&
      password.isNotEmpty &&
      !password.startsWith(_placeholderPrefix);
}

/// Compile-time Development Mode gate and local credential reader.
///
/// Disabled by default (`DEVELOPMENT_MODE=false`) and permanently blocked in
/// release builds (`!kReleaseMode`).
class DevelopmentAccountConfig {
  DevelopmentAccountConfig._();

  static const bool _developmentModeFlag = bool.fromEnvironment(
    'DEVELOPMENT_MODE',
    defaultValue: false,
  );

  /// True only in non-release builds explicitly launched with
  /// `--dart-define=DEVELOPMENT_MODE=true`.
  static bool get isEnabled => !kReleaseMode && _developmentModeFlag;

  /// Pure helper for testing production/release gating logic.
  static bool resolveEnabled({
    required bool isReleaseBuild,
    required bool developmentModeFlag,
  }) {
    return !isReleaseBuild && developmentModeFlag;
  }

  static const String _superAdminId = String.fromEnvironment(
    'DEV_SUPER_ADMIN_IDENTIFIER',
    defaultValue: 'superadmin@handaan.local',
  );
  static const String _superAdminPassword = String.fromEnvironment(
    'DEV_SUPER_ADMIN_PASSWORD',
    defaultValue: '',
  );

  static const String _systemAdminId = String.fromEnvironment(
    'DEV_SYSTEM_ADMIN_IDENTIFIER',
    defaultValue: 'admin@handaan.local',
  );
  static const String _systemAdminPassword = String.fromEnvironment(
    'DEV_SYSTEM_ADMIN_PASSWORD',
    defaultValue: '',
  );

  static const String _customerId = String.fromEnvironment(
    'DEV_CUSTOMER_IDENTIFIER',
    defaultValue: 'customer_dev',
  );
  static const String _customerPassword = String.fromEnvironment(
    'DEV_CUSTOMER_PASSWORD',
    defaultValue: '',
  );

  static const String _verifiedCustomerId = String.fromEnvironment(
    'DEV_VERIFIED_CUSTOMER_IDENTIFIER',
    defaultValue: 'verified@handaan.local',
  );
  static const String _verifiedCustomerPassword = String.fromEnvironment(
    'DEV_VERIFIED_CUSTOMER_PASSWORD',
    defaultValue: '',
  );

  static const String _vendorApplicantId = String.fromEnvironment(
    'DEV_VENDOR_APPLICANT_IDENTIFIER',
    defaultValue: 'applicant@handaan.local',
  );
  static const String _vendorApplicantPassword = String.fromEnvironment(
    'DEV_VENDOR_APPLICANT_PASSWORD',
    defaultValue: '',
  );

  static const String _approvedVendorId = String.fromEnvironment(
    'DEV_APPROVED_VENDOR_IDENTIFIER',
    defaultValue: 'vendor@handaan.local',
  );
  static const String _approvedVendorPassword = String.fromEnvironment(
    'DEV_APPROVED_VENDOR_PASSWORD',
    defaultValue: '',
  );

  /// Returns the six seeded development account options configured for this
  /// build. When credentials are omitted, `hasCredentials` is `false`.
  static List<DevelopmentAccountOption> get accounts => const [
    DevelopmentAccountOption(
      type: DevelopmentAccountType.superAdmin,
      label: 'Super Admin',
      description:
          'Manage System Admin accounts, soft-deleted records, and system-wide audit trails.',
      icon: Icons.admin_panel_settings_outlined,
      accentColor: AppColors.primary,
      backgroundColor: AppColors.primaryLight,
      identifier: _superAdminId,
      password: _superAdminPassword,
      expectedDestination: AccountDestinationType.superAdmin,
    ),
    DevelopmentAccountOption(
      type: DevelopmentAccountType.systemAdmin,
      label: 'System Admin',
      description:
          'Review customer KYC verifications and incoming vendor registration applications.',
      icon: Icons.shield_outlined,
      accentColor: AppColors.secondary,
      backgroundColor: AppColors.secondaryLight,
      identifier: _systemAdminId,
      password: _systemAdminPassword,
      expectedDestination: AccountDestinationType.systemAdmin,
    ),
    DevelopmentAccountOption(
      type: DevelopmentAccountType.customer,
      label: 'Customer',
      description:
          'Unverified customer account with onboarding access to identity verification.',
      icon: Icons.person_outline,
      accentColor: AppColors.textSecondary,
      backgroundColor: AppColors.background,
      identifier: _customerId,
      password: _customerPassword,
      expectedDestination: AccountDestinationType.customer,
    ),
    DevelopmentAccountOption(
      type: DevelopmentAccountType.verifiedCustomer,
      label: 'Verified Customer',
      description:
          'KYC-approved customer account eligible for verified transactions and vendor signup.',
      icon: Icons.verified_user_outlined,
      accentColor: AppColors.accent,
      backgroundColor: AppColors.accentLight,
      identifier: _verifiedCustomerId,
      password: _verifiedCustomerPassword,
      expectedDestination: AccountDestinationType.verifiedCustomer,
    ),
    DevelopmentAccountOption(
      type: DevelopmentAccountType.vendorApplicant,
      label: 'Vendor Applicant',
      description:
          'Verified customer with an active vendor onboarding application under review.',
      icon: Icons.assignment_ind_outlined,
      accentColor: AppColors.warning,
      backgroundColor: AppColors.warningLight,
      identifier: _vendorApplicantId,
      password: _vendorApplicantPassword,
      expectedDestination: AccountDestinationType.vendorApplicant,
    ),
    DevelopmentAccountOption(
      type: DevelopmentAccountType.approvedVendor,
      label: 'Approved Vendor',
      description:
          'Approved event-service vendor account with access to the Vendor Dashboard.',
      icon: Icons.storefront_outlined,
      accentColor: AppColors.success,
      backgroundColor: AppColors.successLight,
      identifier: _approvedVendorId,
      password: _approvedVendorPassword,
      expectedDestination: AccountDestinationType.approvedVendor,
    ),
  ];
}
