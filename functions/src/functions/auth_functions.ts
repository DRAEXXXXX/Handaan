import * as crypto from 'node:crypto';
import * as admin from 'firebase-admin';
import { HttpsError, onCall } from 'firebase-functions/v2/https';
import { EnvelopeEncryptionService } from '../security/kms_encryption';
import { UsernameService } from '../services/username_service';

const POLICY_VERSION = '2026-12-01';
const EMAIL_REGEX = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const TWO_FACTOR_TTL_MS = 5 * 60 * 1000;
const TWO_FACTOR_RESEND_COOLDOWN_MS = 30 * 1000;
const TWO_FACTOR_MAX_ATTEMPTS = 5;

function requireNonEmptyString(val: unknown, fieldName: string, maxLen = 200): string {
  if (typeof val !== 'string' || val.trim().length === 0) {
    throw new HttpsError('invalid-argument', `${fieldName} is required.`);
  }
  const trimmed = val.trim();
  if (trimmed.length > maxLen) {
    throw new HttpsError('invalid-argument', `${fieldName} exceeds maximum length.`);
  }
  return trimmed;
}

async function createTwoFactorChallenge(
  db: admin.firestore.Firestore,
  uid: string,
  destination: string,
  isResend = false,
) {
  const now = Date.now();
  const ref = db.collection('two_factor_challenges').doc(uid);

  if (isResend) {
    const existing = await ref.get();
    if (existing.exists) {
      const resendAt = (existing.data()?.resendAvailableAt as admin.firestore.Timestamp | undefined)?.toMillis();
      if (resendAt && now < resendAt) {
        const waitSec = Math.ceil((resendAt - now) / 1000);
        throw new HttpsError(
          'resource-exhausted',
          `Please wait ${waitSec} seconds before requesting a new code.`,
        );
      }
    }
  }

  const code = Array.from({ length: 6 }, () => crypto.randomInt(0, 10).toString()).join('');
  const expiresAtMs = now + TWO_FACTOR_TTL_MS;
  const resendAvailableAtMs = now + TWO_FACTOR_RESEND_COOLDOWN_MS;

  await ref.set({
    uid,
    code,
    destination,
    verified: false,
    attempts: 0,
    expiresAt: admin.firestore.Timestamp.fromMillis(expiresAtMs),
    resendAvailableAt: admin.firestore.Timestamp.fromMillis(resendAvailableAtMs),
    updatedAt: admin.firestore.FieldValue.serverTimestamp(),
  });

  return {
    channelLabel: 'Email',
    destination,
    expiresAtMs,
    resendAvailableAtMs,
    generatedCode: code,
  };
}

export function buildAuthFunctions(
  app: admin.app.App,
  encryption: EnvelopeEncryptionService,
) {
  const db = app.firestore();
  const auth = app.auth();
  const usernameService = new UsernameService(db, encryption);

  const registerCustomer = onCall(async (request) => {
    const data = (request.data ?? {}) as Record<string, unknown>;

    const firstName = requireNonEmptyString(data.firstName, 'First Name', 100);
    const surname = requireNonEmptyString(data.surname, 'Surname', 100);
    const email = requireNonEmptyString(data.email, 'Email Address', 254).toLowerCase();
    const rawUsername = requireNonEmptyString(data.username, 'Username', 30);
    const password = typeof data.password === 'string' ? data.password : '';
    const termsAccepted = data.termsAccepted === true;
    const advertisementConsent = data.advertisementConsent === true;

    if (!EMAIL_REGEX.test(email)) {
      throw new HttpsError('invalid-argument', 'Please enter a valid email address.');
    }
    if (password.length < 8) {
      throw new HttpsError(
        'invalid-argument',
        'Password must be at least 8 characters long.',
      );
    }
    if (!termsAccepted) {
      throw new HttpsError(
        'failed-precondition',
        'You must accept the Terms and Conditions to register.',
      );
    }

    // Pre-check username availability before creating Firebase Auth user
    const { lookupToken } = await usernameService.computeLookupToken(rawUsername);
    const existingUsername = await db.collection('usernames').doc(lookupToken).get();
    if (existingUsername.exists) {
      throw new HttpsError(
        'already-exists',
        'That username is already taken. Please choose another.',
      );
    }

    // Check email uniqueness
    try {
      await auth.getUserByEmail(email);
      throw new HttpsError(
        'already-exists',
        'An account with this email address already exists.',
      );
    } catch (err: unknown) {
      const code = (err as { code?: string }).code;
      if (err instanceof HttpsError) throw err;
      if (code !== 'auth/user-not-found') {
        throw new HttpsError('internal', 'Unable to verify email availability.');
      }
    }

    // Create Firebase Auth user (password never stored or logged by backend)
    const userRecord = await auth.createUser({
      email,
      password,
      displayName: `${firstName} ${surname}`,
    });

    const uid = userRecord.uid;

    try {
      await db.runTransaction(async (tx) => {
        const { lookupToken: reservedLookup } =
          await usernameService.reserveInTransaction(tx, uid, rawUsername);

        tx.set(db.collection('users').doc(uid), {
          uid,
          firstName,
          surname,
          username: rawUsername,
          normalizedUsernameLookup: reservedLookup,
          email,
          role: 'customer',
          accountStatus: 'unverified',
          verificationStatus: 'not_submitted',
          vendorApplicationStatus: 'not_applied',
          advertisementConsent: {
            accepted: advertisementConsent,
            policyVersion: POLICY_VERSION,
            updatedAt: admin.firestore.FieldValue.serverTimestamp(),
          },
          termsAcceptance: {
            accepted: true,
            policyVersion: POLICY_VERSION,
            acceptedAt: admin.firestore.FieldValue.serverTimestamp(),
          },
          createdAt: admin.firestore.FieldValue.serverTimestamp(),
          updatedAt: admin.firestore.FieldValue.serverTimestamp(),
        });
      });
    } catch (err) {
      // Controlled recovery: remove orphaned Auth user if Firestore persistence fails
      await auth.deleteUser(uid).catch(() => undefined);
      if (err instanceof HttpsError) throw err;
      throw new HttpsError(
        'internal',
        'Registration could not be completed. Please try again.',
      );
    }

    const twoFactorChallenge = await createTwoFactorChallenge(db, uid, email);

    return {
      uid,
      email,
      twoFactorChallenge,
    };
  });

  const resolveUsername = onCall(async (request) => {
    const data = (request.data ?? {}) as Record<string, unknown>;
    const username = requireNonEmptyString(data.username, 'Username', 30);
    const email = await usernameService.resolveEmailForUsername(username, auth);
    return { email };
  });

  const issueTwoFactorChallenge = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const uid = request.auth.uid;
    const isResend = Boolean((request.data as Record<string, unknown> | undefined)?.isResend);
    const userRecord = await auth.getUser(uid);
    const destination = userRecord.email ?? 'registered email';
    return createTwoFactorChallenge(db, uid, destination, isResend);
  });

  const verifyTwoFactorCode = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const uid = request.auth.uid;
    const code = requireNonEmptyString(
      (request.data as Record<string, unknown> | undefined)?.code,
      'Verification Code',
      6,
    );

    if (!/^\d{6}$/.test(code)) {
      throw new HttpsError(
        'invalid-argument',
        'Please enter a valid 6-digit verification code.',
      );
    }

    const ref = db.collection('two_factor_challenges').doc(uid);
    const snap = await ref.get();
    if (!snap.exists) {
      throw new HttpsError(
        'failed-precondition',
        'No active 2FA challenge found. Please request a new code.',
      );
    }

    const data = snap.data()!;
    const expiresAt = (data.expiresAt as admin.firestore.Timestamp).toMillis();
    const attempts = Number(data.attempts ?? 0);
    const storedCode = String(data.code ?? '');

    if (Date.now() > expiresAt) {
      throw new HttpsError(
        'deadline-exceeded',
        'This verification code has expired. Please request a new code.',
      );
    }

    if (attempts >= TWO_FACTOR_MAX_ATTEMPTS) {
      throw new HttpsError(
        'resource-exhausted',
        'Too many invalid attempts. Please request a new verification code.',
      );
    }

    if (code !== storedCode) {
      await ref.update({ attempts: attempts + 1 });
      throw new HttpsError(
        'invalid-argument',
        'Invalid verification code. Please try again.',
      );
    }

    await ref.update({
      verified: true,
      verifiedAt: admin.firestore.FieldValue.serverTimestamp(),
    });

    return { verified: true };
  });

  const clearTwoFactorChallenge = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    await db.collection('two_factor_challenges').doc(request.auth.uid).delete();
    return { cleared: true };
  });

  const getTwoFactorStatus = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const snap = await db
      .collection('two_factor_challenges')
      .doc(request.auth.uid)
      .get();
    return {
      verified: snap.exists && snap.data()?.verified === true,
    };
  });

  return {
    registerCustomer,
    resolveUsername,
    issueTwoFactorChallenge,
    verifyTwoFactorCode,
    clearTwoFactorChallenge,
    getTwoFactorStatus,
  };
}
