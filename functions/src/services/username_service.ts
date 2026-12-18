import * as admin from 'firebase-admin';
import { HttpsError } from 'firebase-functions/v2/https';
import { EnvelopeEncryptionService } from '../security/kms_encryption';

export function normalizeUsername(raw: string): string {
  const trimmed = (raw ?? '').trim();
  if (/\s/.test(trimmed)) {
    throw new HttpsError(
      'invalid-argument',
      'Username cannot contain whitespace.',
    );
  }
  if (!/^[a-zA-Z0-9._-]{3,30}$/.test(trimmed)) {
    throw new HttpsError(
      'invalid-argument',
      'Username must be 3-30 characters using letters, numbers, dots, underscores, or hyphens.',
    );
  }
  return trimmed.toLowerCase();
}

/**
 * Manages username normalization, keyed-HMAC lookup tokens, atomic reservation,
 * and privacy-preserving resolution for sign-in.
 */
export class UsernameService {
  constructor(
    private readonly db: admin.firestore.Firestore,
    private readonly encryption: EnvelopeEncryptionService,
  ) {}

  async computeLookupToken(username: string): Promise<{
    normalized: string;
    lookupToken: string;
  }> {
    const normalized = normalizeUsername(username);
    const lookupToken = await this.encryption.computeLookupToken(normalized);
    return { normalized, lookupToken };
  }

  /**
   * Atomically checks and reserves a username inside an active Firestore transaction.
   */
  async reserveInTransaction(
    tx: admin.firestore.Transaction,
    uid: string,
    username: string,
  ): Promise<{ normalized: string; lookupToken: string }> {
    const { normalized, lookupToken } = await this.computeLookupToken(username);
    const ref = this.db.collection('usernames').doc(lookupToken);
    const existing = await tx.get(ref);

    if (existing.exists) {
      throw new HttpsError(
        'already-exists',
        'That username is already taken. Please choose another.',
      );
    }

    tx.set(ref, {
      uid,
      createdAt: admin.firestore.FieldValue.serverTimestamp(),
    });

    return { normalized, lookupToken };
  }

  /**
   * Resolves a username to its registered Firebase Auth email without exposing
   * any other customer profile information.
   */
  async resolveEmailForUsername(
    username: string,
    auth: admin.auth.Auth,
  ): Promise<string> {
    const { lookupToken } = await this.computeLookupToken(username);
    const snap = await this.db.collection('usernames').doc(lookupToken).get();
    if (!snap.exists) {
      throw new HttpsError(
        'not-found',
        'No account found with that username.',
      );
    }

    const uid = snap.data()?.uid as string | undefined;
    if (!uid) {
      throw new HttpsError('not-found', 'Account identity could not be resolved.');
    }

    const userRecord = await auth.getUser(uid);
    if (!userRecord.email) {
      throw new HttpsError('not-found', 'No email associated with account.');
    }

    return userRecord.email;
  }
}
