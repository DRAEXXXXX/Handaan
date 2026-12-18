import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/foundation.dart' show kDebugMode;

import 'firestore_service.dart';
import 'two_factor_service.dart';

/// Coordinates customer registration, username-resolved sign-in,
/// and sign-out directly through Firebase Auth and Firestore.
class AuthService {
  /// Formats [FirebaseAuthException] errors so release builds show safe messages
  /// while development builds (`kDebugMode`) include the exact Firebase error code.
  static String formatAuthException(FirebaseAuthException e) {
    final friendly = switch (e.code) {
      'invalid-credential' =>
        'Invalid email/username or password, or the account is not provisioned in Firebase Auth.',
      'user-not-found' => 'No account found with that email or username.',
      'wrong-password' => 'Incorrect password. Please check your credentials.',
      'invalid-email' => 'The email address format is invalid.',
      'user-disabled' => 'This account has been disabled.',
      'too-many-requests' =>
        'Too many authentication attempts. Please wait a moment and try again.',
      'network-request-failed' =>
        'Network error while contacting Firebase Authentication.',
      'operation-not-allowed' =>
        'Email/Password sign-in is not enabled in Firebase Authentication.',
      'email-already-in-use' =>
        'An account with this email address already exists.',
      'weak-password' =>
        'Password is too weak. Please use at least 8 characters.',
      'username-already-in-use' ||
      'terms-not-accepted' ||
      'user-creation-failed' ||
      'sign-in-failed' =>
        e.message ?? 'Authentication failed.',
      _ => e.message ?? 'Authentication failed.',
    };

    if (kDebugMode) {
      final raw = e.message?.trim();
      if (raw != null && raw.isNotEmpty && raw != friendly) {
        return '[${e.code}] $friendly ($raw)';
      }
      return '[${e.code}] $friendly';
    }
    return friendly;
  }
  AuthService({
    FirebaseAuth? auth,
    FirestoreService? firestoreService,
    TwoFactorService? twoFactorService,
  })  : _authOverride = auth,
        _firestore = firestoreService ?? FirestoreService(),
        _twoFactor = twoFactorService ?? TwoFactorService();

  final FirebaseAuth? _authOverride;
  final FirestoreService _firestore;
  final TwoFactorService _twoFactor;

  FirebaseAuth get _auth => _authOverride ?? FirebaseAuth.instance;

  User? get currentUser => _auth.currentUser;
  Stream<User?> get authStateChanges => _auth.authStateChanges();

  /// Registers a new customer account via Firebase Auth (`createUserWithEmailAndPassword`)
  /// and persists the initial Customer (Unverified) profile in Firestore.
  Future<TwoFactorChallengeInfo> registerCustomer({
    required String firstName,
    required String surname,
    required String email,
    required String username,
    required String password,
    required bool acceptedTerms,
    required bool marketingOptIn,
  }) async {
    if (!acceptedTerms) {
      throw FirebaseAuthException(
        code: 'terms-not-accepted',
        message: 'You must accept the Terms and Conditions to proceed.',
      );
    }

    final available = await _firestore.isUsernameAvailable(username);
    if (!available) {
      throw FirebaseAuthException(
        code: 'username-already-in-use',
        message: 'That username is already taken. Please choose another.',
      );
    }

    final credential = await _auth.createUserWithEmailAndPassword(
      email: email.trim().toLowerCase(),
      password: password,
    );

    final user = credential.user;
    if (user == null) {
      throw FirebaseAuthException(
        code: 'user-creation-failed',
        message: 'Unable to create account. Please try again.',
      );
    }

    await user.updateDisplayName('${firstName.trim()} ${surname.trim()}');

    try {
      await _firestore.createCustomerProfile(
        uid: user.uid,
        firstName: firstName,
        surname: surname,
        email: email,
        username: username,
        acceptedTerms: acceptedTerms,
        marketingOptIn: marketingOptIn,
      );
    } catch (e) {
      // Controlled recovery: remove orphaned Auth account if Firestore fails.
      await user.delete();
      rethrow;
    }

    return _twoFactor.issueChallenge(
      uid: user.uid,
      destination: email.trim().toLowerCase(),
    );
  }

  /// Signs in using either an email address or a registered username,
  /// then issues a 2FA challenge.
  Future<TwoFactorChallengeInfo> signInWithIdentifier({
    required String identifier,
    required String password,
  }) async {
    final trimmed = identifier.trim();
    String resolvedEmail;

    if (trimmed.contains('@')) {
      resolvedEmail = trimmed.toLowerCase();
    } else {
      final lookedUp = await _firestore.resolveEmailByUsername(trimmed);
      if (lookedUp == null || lookedUp.isEmpty) {
        throw FirebaseAuthException(
          code: 'user-not-found',
          message: 'No account found with that username.',
        );
      }
      resolvedEmail = lookedUp;
    }

    final credential = await _auth.signInWithEmailAndPassword(
      email: resolvedEmail,
      password: password,
    );

    final user = credential.user;
    if (user == null) {
      throw FirebaseAuthException(
        code: 'sign-in-failed',
        message: 'Unable to sign in. Please try again.',
      );
    }

    return _twoFactor.issueChallenge(
      uid: user.uid,
      destination: resolvedEmail,
    );
  }

  /// Clears 2FA state and signs out of Firebase Authentication.
  Future<void> signOut() async {
    final uid = _auth.currentUser?.uid;
    if (uid != null) {
      try {
        await _twoFactor.clearChallenge(uid);
      } catch (_) {
        // Proceed with client sign-out even if cleanup fails.
      }
    }
    await _auth.signOut();
  }
}
