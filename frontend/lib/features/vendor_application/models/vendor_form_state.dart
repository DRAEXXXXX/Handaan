import 'package:flutter/material.dart';

import '../../../shared/widgets/file_upload_box.dart';

/// Holds in-progress form inputs and long-lived [TextEditingController]s
/// across the 5-step Vendor Application flow so rebuilds never leak or reset
/// cursor positions.
class VendorFormState {
  // Step 1: Business and Identity Details
  final TextEditingController legalBusinessNameController =
      TextEditingController();
  String? businessEntityType;
  final TextEditingController businessOperatingAddressController =
      TextEditingController();

  /// Dedicated Service Coverage Area input retained in form state.
  ///
  /// Note: Current Firestore `vendor_applications/{uid}.businessDetails` rules
  /// only allow `legalBusinessName`, `businessEntityType`,
  /// `businessOperatingAddress`, `yearsInOperation`, and `numberOfStaff`, so
  /// this value is kept distinct from `businessOperatingAddress` until schema
  /// persistence for `serviceCoverage` is added.
  final TextEditingController serviceCoverageAreaController =
      TextEditingController();
  final TextEditingController yearsInOperationController =
      TextEditingController();
  final TextEditingController numberOfStaffController = TextEditingController();

  // Step 2: Primary and Event-Day Contacts
  final TextEditingController primaryFullNameController =
      TextEditingController();
  final TextEditingController primaryRoleController = TextEditingController();
  final TextEditingController primaryMainNumberController =
      TextEditingController();
  final TextEditingController primaryBackupNumberController =
      TextEditingController();
  final TextEditingController primaryEmailController = TextEditingController();

  final TextEditingController onsiteFullNameController =
      TextEditingController();
  final TextEditingController onsiteRoleController = TextEditingController();
  final TextEditingController onsiteMainNumberController =
      TextEditingController();
  final TextEditingController onsiteBackupNumberController =
      TextEditingController();
  final TextEditingController onsiteEmailController = TextEditingController();

  // Step 3: Services and Portfolio
  List<PickedFileItem> portfolioFiles = [];
  List<String> selectedCategories = [];
  List<String> selectedSpecialties = [];

  // Step 4: Compliance and Permits
  List<PickedFileItem> permitFiles = [];
  final TextEditingController taxTinController = TextEditingController();

  // Step 5: Payouts and Legal Agreements
  String? payoutMethod;
  final TextEditingController accountNameController = TextEditingController();
  final TextEditingController accountNumberController = TextEditingController();
  bool taxAcknowledged = false;
  bool termsAccepted = false;

  String get legalBusinessName => legalBusinessNameController.text;
  set legalBusinessName(String v) => legalBusinessNameController.text = v;

  String get businessOperatingAddress =>
      businessOperatingAddressController.text;
  set businessOperatingAddress(String v) =>
      businessOperatingAddressController.text = v;

  String get serviceCoverageArea => serviceCoverageAreaController.text;
  set serviceCoverageArea(String v) => serviceCoverageAreaController.text = v;

  String get yearsInOperation => yearsInOperationController.text;
  set yearsInOperation(String v) => yearsInOperationController.text = v;

  String get numberOfStaff => numberOfStaffController.text;
  set numberOfStaff(String v) => numberOfStaffController.text = v;

  String get primaryFullName => primaryFullNameController.text;
  set primaryFullName(String v) => primaryFullNameController.text = v;

  String get primaryRole => primaryRoleController.text;
  set primaryRole(String v) => primaryRoleController.text = v;

  String get primaryMainNumber => primaryMainNumberController.text;
  set primaryMainNumber(String v) => primaryMainNumberController.text = v;

  String get primaryBackupNumber => primaryBackupNumberController.text;
  set primaryBackupNumber(String v) => primaryBackupNumberController.text = v;

  String get primaryEmail => primaryEmailController.text;
  set primaryEmail(String v) => primaryEmailController.text = v;

  String get onsiteFullName => onsiteFullNameController.text;
  set onsiteFullName(String v) => onsiteFullNameController.text = v;

  String get onsiteRole => onsiteRoleController.text;
  set onsiteRole(String v) => onsiteRoleController.text = v;

  String get onsiteMainNumber => onsiteMainNumberController.text;
  set onsiteMainNumber(String v) => onsiteMainNumberController.text = v;

  String get onsiteBackupNumber => onsiteBackupNumberController.text;
  set onsiteBackupNumber(String v) => onsiteBackupNumberController.text = v;

  String get onsiteEmail => onsiteEmailController.text;
  set onsiteEmail(String v) => onsiteEmailController.text = v;

  String get taxTin => taxTinController.text;
  set taxTin(String v) => taxTinController.text = v;

  String get accountName => accountNameController.text;
  set accountName(String v) => accountNameController.text = v;

  String get accountNumber => accountNumberController.text;
  set accountNumber(String v) => accountNumberController.text = v;

  bool get hasAnyInput =>
      legalBusinessName.trim().isNotEmpty ||
      businessEntityType != null ||
      businessOperatingAddress.trim().isNotEmpty ||
      serviceCoverageArea.trim().isNotEmpty ||
      yearsInOperation.trim().isNotEmpty ||
      numberOfStaff.trim().isNotEmpty ||
      primaryFullName.trim().isNotEmpty ||
      portfolioFiles.isNotEmpty ||
      selectedCategories.isNotEmpty ||
      selectedSpecialties.isNotEmpty ||
      permitFiles.isNotEmpty ||
      taxTin.trim().isNotEmpty ||
      payoutMethod != null ||
      accountName.trim().isNotEmpty ||
      accountNumber.trim().isNotEmpty;

  void dispose() {
    legalBusinessNameController.dispose();
    businessOperatingAddressController.dispose();
    serviceCoverageAreaController.dispose();
    yearsInOperationController.dispose();
    numberOfStaffController.dispose();
    primaryFullNameController.dispose();
    primaryRoleController.dispose();
    primaryMainNumberController.dispose();
    primaryBackupNumberController.dispose();
    primaryEmailController.dispose();
    onsiteFullNameController.dispose();
    onsiteRoleController.dispose();
    onsiteMainNumberController.dispose();
    onsiteBackupNumberController.dispose();
    onsiteEmailController.dispose();
    taxTinController.dispose();
    accountNameController.dispose();
    accountNumberController.dispose();
  }
}
