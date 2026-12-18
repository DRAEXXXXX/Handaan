import 'package:firebase_auth/firebase_auth.dart';

import '../../../core/navigation/account_destination_resolver.dart';
import '../../../core/services/auth_service.dart';
import '../../../core/services/two_factor_service.dart';
import '../../../core/state/app_session.dart';
import '../config/development_account_config.dart';

/// Raised when Development Mode account switching fails or is disabled.
class DevelopmentAuthException implements Exception {
  const DevelopmentAuthException(this.message);

  final String message;

  @override
  String toString() => message;
}

/// Outcome returned after authenticating a development account through the
/// real Firebase Authentication, 2FA, and [AppSession] pipeline.
class DevelopmentSignInResult {
  const DevelopmentSignInResult({
    required this.account,
    required this.uid,
    required this.destinationType,
    this.email,
  });

  final DevelopmentAccountOption account;
  final String uid;
  final AccountDestinationType destinationType;
  final String? email;
}

typedef SignInWithIdentifierFn =
    Future<TwoFactorChallengeInfo> Function({
      required String identifier,
      required String password,
    });
typedef VerifyTwoFactorCodeFn =
    Future<void> Function({required String uid, required String code});
typedef VoidAsyncFn = Future<void> Function();
typedef StringGetterFn = String? Function();
typedef BoolGetterFn = bool Function();
typedef DestinationGetterFn = AccountDestinationType Function();

/// Orchestrates Development Mode account switching strictly on top of the
/// existing [AuthService], [TwoFactorService], and [AppSession] architecture.
///
/// Never simulates authentication, mints fake tokens, or mutates Firestore
/// roles. When explicitly enabled in a non-release development build, it
/// executes the real 2FA challenge verification using the challenge generated
/// by [AuthService.signInWithIdentifier].
class DevelopmentAccountService {
  DevelopmentAccountService({
    this._authService,
    this._twoFactorService,
    this._session,
    this._isEnabledOverride,
    this._signInWithIdentifierFn,
    this._verifyTwoFactorCodeFn,
    this._completeTwoFactorFn,
    this._signOutFn,
    this._hasActiveSessionFn,
    this._currentUidFn,
    this._currentEmailFn,
    this._isAuthenticatedFn,
    this._hasLoadedProfileFn,
    this._resolveDestinationFn,
  });

  final AuthService? _authService;
  final TwoFactorService? _twoFactorService;
  final AppSession? _session;
  final bool? _isEnabledOverride;
  final SignInWithIdentifierFn? _signInWithIdentifierFn;
  final VerifyTwoFactorCodeFn? _verifyTwoFactorCodeFn;
  final VoidAsyncFn? _completeTwoFactorFn;
  final VoidAsyncFn? _signOutFn;
  final BoolGetterFn? _hasActiveSessionFn;
  final StringGetterFn? _currentUidFn;
  final StringGetterFn? _currentEmailFn;
  final BoolGetterFn? _isAuthenticatedFn;
  final BoolGetterFn? _hasLoadedProfileFn;
  final DestinationGetterFn? _resolveDestinationFn;

  bool get isEnabled => _isEnabledOverride ?? DevelopmentAccountConfig.isEnabled;

  AuthService get _resolvedAuth => _authService ?? AuthService();
  TwoFactorService get _resolvedTwoFactor =>
      _twoFactorService ?? TwoFactorService();
  AppSession get _resolvedSession => _session ?? AppSession.instance;

  Future<DevelopmentSignInResult> signInAs(
    DevelopmentAccountOption option,
  ) async {
    if (!isEnabled) {
      throw const DevelopmentAuthException(
        'Development Mode is disabled in this build.',
      );
    }

    if (!option.hasCredentials) {
      throw DevelopmentAuthException(
        'No local development credentials configured for ${option.label}. '
        'Copy frontend/config/dev_accounts.example.json to '
        'frontend/config/dev_accounts.json, set the local password, and launch '
        'with --dart-define-from-file=config/dev_accounts.json.',
      );
    }

    final hasActiveSession =
        _hasActiveSessionFn?.call() ??
        (_resolvedSession.firebaseUser != null ||
            _resolvedSession.isAuthenticated);
    if (hasActiveSession) {
      await _performSignOut();
    }

    late final TwoFactorChallengeInfo challenge;
    try {
      final signIn =
          _signInWithIdentifierFn ?? _resolvedAuth.signInWithIdentifier;
      challenge = await signIn(
        identifier: option.identifier,
        password: option.password,
      );
    } on FirebaseAuthException catch (e) {
      throw DevelopmentAuthException(AuthService.formatAuthException(e));
    } catch (e) {
      throw DevelopmentAuthException(
        'Authentication failed for ${option.label} (${option.identifier}): $e',
      );
    }

    final uid = _currentUidFn?.call() ?? _resolvedAuth.currentUser?.uid;
    if (uid == null || uid.isEmpty) {
      await _safeSignOut();
      throw DevelopmentAuthException(
        'Firebase Authentication succeeded without an active user UID for '
        '${option.identifier}.',
      );
    }

    try {
      final verifyCode =
          _verifyTwoFactorCodeFn ?? _resolvedTwoFactor.verifyCode;
      await verifyCode(uid: uid, code: challenge.generatedCode);

      final complete2fa =
          _completeTwoFactorFn ??
          _resolvedSession.completeTwoFactorVerification;
      await complete2fa();
    } on TwoFactorException catch (e) {
      await _safeSignOut();
      throw DevelopmentAuthException(
        'Two-factor verification failed for ${option.label}: ${e.message}',
      );
    } catch (e) {
      await _safeSignOut();
      throw DevelopmentAuthException(
        'Failed to complete session initialization for ${option.label}: $e',
      );
    }

    final isAuthenticated =
        _isAuthenticatedFn?.call() ?? _resolvedSession.isAuthenticated;
    final hasLoadedProfile =
        _hasLoadedProfileFn?.call() ??
        (_resolvedSession.currentUser != null ||
            _resolvedSession.currentAdmin != null);

    if (!isAuthenticated || !hasLoadedProfile) {
      await _safeSignOut();
      throw DevelopmentAuthException(
        'Signed in as ${option.identifier}, but no Firestore user or '
        'administrator record was found. Provision the development accounts via '
        'backend seeders (`python -m app.scripts.seeders.seed_all`).',
      );
    }

    final resolvedDestination =
        _resolveDestinationFn?.call() ??
        AccountDestinationResolver.resolveType(_resolvedSession);

    if (resolvedDestination != option.expectedDestination) {
      await _safeSignOut();
      throw DevelopmentAuthException(
        'Authenticated ${option.identifier}, but its backend profile/claims '
        'resolved to "${resolvedDestination.label}" instead of the expected '
        '"${option.expectedDestination.label}". Check the seeded account '
        'claims and Firestore status before retrying.',
      );
    }

    final email =
        _currentEmailFn?.call() ??
        _resolvedSession.currentUser?.email ??
        _resolvedSession.currentAdmin?.email ??
        _resolvedAuth.currentUser?.email;

    return DevelopmentSignInResult(
      account: option,
      uid: uid,
      destinationType: resolvedDestination,
      email: email,
    );
  }

  Future<void> _performSignOut() async {
    final signOut = _signOutFn ?? _resolvedSession.signOut;
    await signOut();
  }

  Future<void> _safeSignOut() async {
    try {
      await _performSignOut();
    } catch (_) {
      // Preserve the primary authentication/provisioning error.
    }
  }
}
