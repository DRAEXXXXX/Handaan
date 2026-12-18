import 'dart:async';

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/foundation.dart';

import '../../features/admin/models/admin_model.dart';
import '../../features/admin/services/admin_service.dart';
import '../../firebase_options.dart';
import '../models/account_verification.dart';
import '../models/user_account.dart';
import '../models/vendor_application.dart';
import '../preview/preview_marketplace_repository.dart';
import '../services/auth_service.dart';
import '../services/firestore_service.dart';
import '../services/two_factor_service.dart';

/// Centralized application state managing Firebase initialization,
/// authentication + 2FA gate, customer verification, and vendor application status.
class AppSession extends ChangeNotifier {
  AppSession._();

  static final AppSession instance = AppSession._();

  FirestoreService? _firestoreService;
  TwoFactorService? _twoFactorService;
  AuthService? _authService;
  StreamSubscription<UserAccount?>? _profileSub;

  bool _isInitialized = false;
  bool _isTwoFactorVerified = false;
  String? _initializationError;

  UserAccount? _currentUser;
  AccountVerification? _currentVerification;
  VendorApplication? _currentVendorApplication;
  AdminAccount? _currentAdmin;

  bool get isInitialized => _isInitialized;
  String? get initializationError => _initializationError;

  /// True only when Firebase Auth has a user AND 2FA has been completed.
  bool get isAuthenticated =>
      _authService?.currentUser != null && _isTwoFactorVerified;

  bool get isTwoFactorVerified => _isTwoFactorVerified;
  User? get firebaseUser => _authService?.currentUser;
  UserAccount? get currentUser => _currentUser;
  AccountVerification? get currentVerification => _currentVerification;
  VendorApplication? get currentVendorApplication => _currentVendorApplication;
  AdminAccount? get currentAdmin => _currentAdmin;

  bool get isAdmin =>
      isAuthenticated && (_currentAdmin?.isActive ?? false);
  bool get isSuperAdmin =>
      isAdmin && (_currentAdmin?.isSuperAdmin ?? false);
  bool get isSystemAdmin =>
      isAdmin && _currentAdmin?.role == AdminRole.systemAdmin;

  VerificationStatus get verificationStatus =>
      _currentUser?.verificationStatus ?? VerificationStatus.notSubmitted;

  bool get isVerifiedCustomer =>
      isAuthenticated && verificationStatus.isVerified;

  bool get canPerformVerifiedTransactions => isVerifiedCustomer;
  bool get canAccessVendorApplication => isVerifiedCustomer;
  bool get isApprovedVendor =>
      isAuthenticated && (_currentUser?.isApprovedVendor ?? false);

  static const bool useFirebaseEmulator = bool.fromEnvironment(
    'USE_FIREBASE_EMULATOR',
    defaultValue: false,
  );

  String get _emulatorHost {
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      return '10.0.2.2';
    }
    return '127.0.0.1';
  }

  /// Initializes Firebase, checks existing auth + 2FA session, and loads records.
  Future<void> initialize() async {
    if (_isInitialized) return;

    try {
      if (Firebase.apps.isEmpty) {
        await Firebase.initializeApp(
          options: DefaultFirebaseOptions.currentPlatform,
        );
      }

      if (useFirebaseEmulator) {
        final host = _emulatorHost;
        await FirebaseAuth.instance.useAuthEmulator(host, 9099);
        FirebaseFirestore.instance.useFirestoreEmulator(host, 8080);
        FirebaseFunctions.instance.useFunctionsEmulator(host, 5001);
      }

      _firestoreService = FirestoreService();
      _twoFactorService = TwoFactorService();
      _authService = AuthService(
        firestoreService: _firestoreService,
        twoFactorService: _twoFactorService,
      );

      final user = _authService?.currentUser;
      if (user != null) {
        _isTwoFactorVerified =
            await _twoFactorService!.isChallengeVerified(user.uid);
        if (_isTwoFactorVerified) {
          await _loadUserRecords(user.uid);
        }
      }

      _initializationError = null;
    } catch (e) {
      _initializationError = e.toString();
    } finally {
      _isInitialized = true;
      notifyListeners();
    }
  }

  Future<void> _loadUserRecords(String uid) async {
    final firestore = _firestoreService;
    if (firestore == null) return;
    _currentUser = await firestore.fetchUserProfile(uid);
    _currentVerification = await firestore.fetchAccountVerification(uid);
    _currentVendorApplication = await firestore.fetchVendorApplication(uid);
    _currentAdmin = await AdminService().fetchCurrentAdminProfile();

    await _profileSub?.cancel();
    _profileSub = firestore.watchUserProfile(uid).listen((updated) {
      if (updated != null) {
        _currentUser = updated;
        notifyListeners();
      }
    });
  }

  /// Marks 2FA as verified for the current Firebase Auth session and loads records.
  Future<void> completeTwoFactorVerification() async {
    final user = _authService?.currentUser;
    if (user == null) return;

    _isTwoFactorVerified = true;
    await _loadUserRecords(user.uid);
    notifyListeners();
  }

  /// Refreshes profile, verification, and vendor application records.
  Future<void> refreshAccountRecords() async {
    final user = _authService?.currentUser;
    if (user == null || !_isTwoFactorVerified) return;

    await _loadUserRecords(user.uid);
    notifyListeners();
  }

  /// Terminates Firebase Auth session and clears all authenticated state.
  Future<void> signOut() async {
    await _profileSub?.cancel();
    _profileSub = null;
    await _authService?.signOut();
    _isTwoFactorVerified = false;
    _currentUser = null;
    _currentVerification = null;
    _currentVendorApplication = null;
    _currentAdmin = null;
    PreviewDiscoveryStore.instance.reset();
    notifyListeners();
  }
}
