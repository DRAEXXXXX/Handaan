import * as crypto from 'node:crypto';
import { KeyManagementServiceClient } from '@google-cloud/kms';

export interface EncryptedPayload {
  alg: 'AES-256-GCM';
  keyVersion: string;
  wrappedDek: string;
  iv: string;
  authTag: string;
  ciphertext: string;
}

export interface KeyWrapper {
  wrapKey(dek: Buffer, keyVersion: string): Promise<string>;
  unwrapKey(wrappedDek: string, keyVersion: string): Promise<Buffer>;
  hmacDigest(normalizedValue: string): Promise<string>;
}

/**
 * Production Google Cloud KMS key wrapper for envelope encryption.
 * Key-encryption keys (KEK) never leave Cloud KMS.
 */
export class CloudKmsKeyWrapper implements KeyWrapper {
  private readonly client: KeyManagementServiceClient;
  private readonly kmsKeyName: string;
  private readonly hmacSecret: string;

  constructor(kmsKeyName: string, hmacSecret: string) {
    this.client = new KeyManagementServiceClient();
    this.kmsKeyName = kmsKeyName;
    this.hmacSecret = hmacSecret;
  }

  async wrapKey(dek: Buffer, keyVersion: string): Promise<string> {
    const [result] = await this.client.encrypt({
      name: this.kmsKeyName,
      plaintext: dek,
      additionalAuthenticatedData: Buffer.from(keyVersion, 'utf8'),
    });
    if (!result.ciphertext) {
      throw new Error('Cloud KMS failed to wrap data encryption key.');
    }
    return Buffer.from(result.ciphertext as Uint8Array).toString('base64');
  }

  async unwrapKey(wrappedDek: string, keyVersion: string): Promise<Buffer> {
    const [result] = await this.client.decrypt({
      name: this.kmsKeyName,
      ciphertext: Buffer.from(wrappedDek, 'base64'),
      additionalAuthenticatedData: Buffer.from(keyVersion, 'utf8'),
    });
    if (!result.plaintext) {
      throw new Error('Cloud KMS failed to unwrap data encryption key.');
    }
    return Buffer.from(result.plaintext as Uint8Array);
  }

  async hmacDigest(normalizedValue: string): Promise<string> {
    return crypto
      .createHmac('sha256', this.hmacSecret)
      .update(normalizedValue, 'utf8')
      .digest('hex');
  }
}

/**
 * Local emulator/test-only key wrapper using ephemeral or env-provided keys.
 * Refuses to instantiate in production environments.
 */
export class LocalEmulatorKeyWrapper implements KeyWrapper {
  private readonly kekMap: Map<string, Buffer>;
  private readonly hmacKey: Buffer;

  constructor(
    kekByVersion?: Record<string, Buffer>,
    hmacKey?: Buffer,
  ) {
    const isEmulatorOrTest =
      process.env.FUNCTIONS_EMULATOR === 'true' ||
      process.env.NODE_ENV === 'test' ||
      Boolean(process.env.VITEST);

    if (!isEmulatorOrTest) {
      throw new Error(
        'LocalEmulatorKeyWrapper is forbidden outside Firebase Emulator or test environments.',
      );
    }

    this.kekMap = new Map<string, Buffer>(
      Object.entries(
        kekByVersion ?? {
          v1: crypto.createHash('sha256').update('handaan-emulator-kek-v1').digest(),
          v2: crypto.createHash('sha256').update('handaan-emulator-kek-v2').digest(),
        },
      ),
    );
    this.hmacKey =
      hmacKey ??
      crypto.createHash('sha256').update('handaan-emulator-hmac-key').digest();
  }

  async wrapKey(dek: Buffer, keyVersion: string): Promise<string> {
    const kek = this.kekMap.get(keyVersion);
    if (!kek) {
      throw new Error(`Unknown key version: ${keyVersion}`);
    }
    const iv = crypto.randomBytes(12);
    const cipher = crypto.createCipheriv('aes-256-gcm', kek, iv);
    cipher.setAAD(Buffer.from(keyVersion, 'utf8'));
    const encrypted = Buffer.concat([cipher.update(dek), cipher.final()]);
    const tag = cipher.getAuthTag();
    return Buffer.concat([iv, tag, encrypted]).toString('base64');
  }

  async unwrapKey(wrappedDek: string, keyVersion: string): Promise<Buffer> {
    const kek = this.kekMap.get(keyVersion);
    if (!kek) {
      throw new Error(`Unknown key version: ${keyVersion}`);
    }
    const raw = Buffer.from(wrappedDek, 'base64');
    const iv = raw.subarray(0, 12);
    const tag = raw.subarray(12, 28);
    const ciphertext = raw.subarray(28);
    const decipher = crypto.createDecipheriv('aes-256-gcm', kek, iv);
    decipher.setAAD(Buffer.from(keyVersion, 'utf8'));
    decipher.setAuthTag(tag);
    return Buffer.concat([decipher.update(ciphertext), decipher.final()]);
  }

  async hmacDigest(normalizedValue: string): Promise<string> {
    return crypto
      .createHmac('sha256', this.hmacKey)
      .update(normalizedValue, 'utf8')
      .digest('hex');
  }
}

/**
 * Application-level AES-256-GCM envelope encryption service with key versioning
 * and controlled key rotation.
 */
export class EnvelopeEncryptionService {
  private readonly wrapper: KeyWrapper;
  private readonly activeKeyVersion: string;

  constructor(wrapper?: KeyWrapper, activeKeyVersion?: string) {
    this.activeKeyVersion =
      activeKeyVersion ?? process.env.ENCRYPTION_KEY_VERSION ?? 'v1';

    if (wrapper) {
      this.wrapper = wrapper;
    } else if (process.env.KMS_KEY_NAME && process.env.USERNAME_HMAC_SECRET) {
      this.wrapper = new CloudKmsKeyWrapper(
        process.env.KMS_KEY_NAME,
        process.env.USERNAME_HMAC_SECRET,
      );
    } else {
      this.wrapper = new LocalEmulatorKeyWrapper();
    }
  }

  /**
   * Encrypts a UTF-8 string using a unique 256-bit DEK and a unique 96-bit IV.
   */
  async encryptString(plaintext: string): Promise<EncryptedPayload> {
    const dek = crypto.randomBytes(32);
    const iv = crypto.randomBytes(12);
    const keyVersion = this.activeKeyVersion;

    const cipher = crypto.createCipheriv('aes-256-gcm', dek, iv);
    cipher.setAAD(Buffer.from(`AES-256-GCM:${keyVersion}`, 'utf8'));
    const ciphertext = Buffer.concat([
      cipher.update(plaintext, 'utf8'),
      cipher.final(),
    ]);
    const authTag = cipher.getAuthTag();
    const wrappedDek = await this.wrapper.wrapKey(dek, keyVersion);

    // Zero out DEK buffer after wrapping
    dek.fill(0);

    return {
      alg: 'AES-256-GCM',
      keyVersion,
      wrappedDek,
      iv: iv.toString('base64'),
      authTag: authTag.toString('base64'),
      ciphertext: ciphertext.toString('base64'),
    };
  }

  /**
   * Decrypts an AES-256-GCM envelope payload, verifying authenticity via authTag + AAD.
   */
  async decryptString(payload: EncryptedPayload): Promise<string> {
    if (payload.alg !== 'AES-256-GCM') {
      throw new Error(`Unsupported encryption algorithm: ${payload.alg}`);
    }
    const dek = await this.wrapper.unwrapKey(
      payload.wrappedDek,
      payload.keyVersion,
    );
    try {
      const iv = Buffer.from(payload.iv, 'base64');
      const authTag = Buffer.from(payload.authTag, 'base64');
      const ciphertext = Buffer.from(payload.ciphertext, 'base64');

      const decipher = crypto.createDecipheriv('aes-256-gcm', dek, iv);
      decipher.setAAD(Buffer.from(`AES-256-GCM:${payload.keyVersion}`, 'utf8'));
      decipher.setAuthTag(authTag);

      const plaintext = Buffer.concat([
        decipher.update(ciphertext),
        decipher.final(),
      ]);
      return plaintext.toString('utf8');
    } finally {
      dek.fill(0);
    }
  }

  /**
   * Re-encrypts a payload under [targetKeyVersion] for controlled key rotation.
   */
  async rotatePayload(
    payload: EncryptedPayload,
    targetKeyVersion: string,
  ): Promise<EncryptedPayload> {
    const plaintext = await this.decryptString(payload);
    const rotator = new EnvelopeEncryptionService(
      this.wrapper,
      targetKeyVersion,
    );
    return rotator.encryptString(plaintext);
  }

  /**
   * Computes a keyed HMAC-SHA256 lookup token for normalized exact-match fields.
   */
  async computeLookupToken(normalizedValue: string): Promise<string> {
    return this.wrapper.hmacDigest(normalizedValue);
  }
}
