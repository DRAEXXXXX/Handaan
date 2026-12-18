import 'dart:math';

import 'package:cloud_firestore/cloud_firestore.dart';

/// Thrown when 2FA code generation, resend, or verification fails.
class TwoFactorException implements Exception {
  TwoFactorException(this.message);
  final String message;

  @override
  String toString() => message;
}

/// Metadata returned after issuing a 2FA challenge.
class TwoFactorChallengeInfo {
  const TwoFactorChallengeInfo({
    required this.channelLabel,
    required this.destination,
    required this.expiresAt,
    required this.resendAvailableAt,
    required this.generatedCode,
  });

  final String channelLabel;
  final String destination;
  final DateTime expiresAt;
  final DateTime resendAvailableAt;
  final String generatedCode;
}

/// Manages Firestore-backed 2-Factor Authentication challenges with expiry,
/// attempt limits, and resend cooldown restrictions (Spark-plan compatible).
class TwoFactorService {
  TwoFactorService({FirebaseFirestore? firestore}) : _dbOverride = firestore;

  final FirebaseFirestore? _dbOverride;
  FirebaseFirestore get _db => _dbOverride ?? FirebaseFirestore.instance;
  final _random = Random.secure();

  static const Duration codeTtl = Duration(minutes: 5);
  static const Duration resendCooldown = Duration(seconds: 30);
  static const int maxAttempts = 5;

  CollectionReference<Map<String, dynamic>> get _challenges =>
      _db.collection('two_factor_challenges');

  String _generateOtp() {
    return List.generate(6, (_) => _random.nextInt(10).toString()).join();
  }

  /// Issues a new 6-digit 2FA challenge for [uid], enforcing resend cooldowns
  /// when [isResend] is true.
  Future<TwoFactorChallengeInfo> issueChallenge({
    required String uid,
    required String destination,
    bool isResend = false,
  }) async {
    final now = DateTime.now();
    final docRef = _challenges.doc(uid);

    if (isResend) {
      final existing = await docRef.get();
      if (existing.exists) {
        final resendAt =
            (existing.data()?['resendAvailableAt'] as Timestamp?)?.toDate();
        if (resendAt != null && now.isBefore(resendAt)) {
          final remaining = resendAt.difference(now).inSeconds + 1;
          throw TwoFactorException(
            'Please wait $remaining seconds before requesting a new code.',
          );
        }
      }
    }

    final code = _generateOtp();
    final expiresAt = now.add(codeTtl);
    final resendAvailableAt = now.add(resendCooldown);

    await docRef.set({
      'uid': uid,
      'code': code,
      'destination': destination,
      'verified': false,
      'attempts': 0,
      'expiresAt': Timestamp.fromDate(expiresAt),
      'resendAvailableAt': Timestamp.fromDate(resendAvailableAt),
      'updatedAt': FieldValue.serverTimestamp(),
    });

    return TwoFactorChallengeInfo(
      channelLabel: 'Email',
      destination: destination,
      expiresAt: expiresAt,
      resendAvailableAt: resendAvailableAt,
      generatedCode: code,
    );
  }

  /// Verifies the submitted [code] against the stored challenge for [uid].
  Future<void> verifyCode({
    required String uid,
    required String code,
  }) async {
    final cleanCode = code.trim();
    if (cleanCode.length != 6) {
      throw TwoFactorException('Please enter the 6-digit verification code.');
    }

    final docRef = _challenges.doc(uid);
    final snap = await docRef.get();
    if (!snap.exists) {
      throw TwoFactorException(
        'No active verification challenge found. Please request a new code.',
      );
    }

    final data = snap.data()!;
    final expiresAt = (data['expiresAt'] as Timestamp?)?.toDate();
    final attempts = (data['attempts'] as int?) ?? 0;
    final storedCode = (data['code'] as String?) ?? '';

    if (expiresAt == null || DateTime.now().isAfter(expiresAt)) {
      throw TwoFactorException(
        'This verification code has expired. Please request a new code.',
      );
    }

    if (attempts >= maxAttempts) {
      throw TwoFactorException(
        'Too many invalid attempts. Please request a new verification code.',
      );
    }

    if (cleanCode != storedCode) {
      await docRef.update({'attempts': attempts + 1});
      throw TwoFactorException('Invalid verification code. Please try again.');
    }

    await docRef.update({
      'verified': true,
      'verifiedAt': FieldValue.serverTimestamp(),
    });
  }

  Future<bool> isChallengeVerified(String uid) async {
    try {
      final snap = await _challenges.doc(uid).get();
      if (!snap.exists) return false;
      return (snap.data()?['verified'] as bool?) ?? false;
    } catch (_) {
      return false;
    }
  }

  Future<void> clearChallenge(String uid) async {
    await _challenges.doc(uid).delete();
  }
}
