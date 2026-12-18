import { describe, expect, it } from 'vitest';
import {
  EnvelopeEncryptionService,
  LocalEmulatorKeyWrapper,
} from '../security/kms_encryption';
import { normalizeUsername } from '../services/username_service';

describe('EnvelopeEncryptionService (AES-256-GCM + Key Rotation)', () => {
  it('encrypts and decrypts sensitive strings cleanly', async () => {
    const service = new EnvelopeEncryptionService(
      new LocalEmulatorKeyWrapper(),
      'v1',
    );
    const secret = '123-456-789-000';
    const encrypted = await service.encryptString(secret);

    expect(encrypted.alg).toBe('AES-256-GCM');
    expect(encrypted.keyVersion).toBe('v1');
    expect(encrypted.ciphertext).not.toContain(secret);

    const decrypted = await service.decryptString(encrypted);
    expect(decrypted).toBe(secret);
  });

  it('uses a unique IV and DEK for every encryption call', async () => {
    const service = new EnvelopeEncryptionService(
      new LocalEmulatorKeyWrapper(),
      'v1',
    );
    const a = await service.encryptString('Same Address 123');
    const b = await service.encryptString('Same Address 123');

    expect(a.iv).not.toBe(b.iv);
    expect(a.wrappedDek).not.toBe(b.wrappedDek);
    expect(a.ciphertext).not.toBe(b.ciphertext);
  });

  it('rejects tampered ciphertext via authenticated encryption tag', async () => {
    const service = new EnvelopeEncryptionService(
      new LocalEmulatorKeyWrapper(),
      'v1',
    );
    const encrypted = await service.encryptString('09171234567');
    const tampered = {
      ...encrypted,
      ciphertext: Buffer.from('tampered-data').toString('base64'),
    };

    await expect(service.decryptString(tampered)).rejects.toThrow();
  });

  it('rotates encrypted payloads from v1 to v2', async () => {
    const wrapper = new LocalEmulatorKeyWrapper();
    const v1Service = new EnvelopeEncryptionService(wrapper, 'v1');
    const v2Service = new EnvelopeEncryptionService(wrapper, 'v2');

    const encryptedV1 = await v1Service.encryptString('Confidential Street');
    expect(encryptedV1.keyVersion).toBe('v1');

    const rotatedV2 = await v1Service.rotatePayload(encryptedV1, 'v2');
    expect(rotatedV2.keyVersion).toBe('v2');
    expect(await v2Service.decryptString(rotatedV2)).toBe('Confidential Street');
  });

  it('refuses LocalEmulatorKeyWrapper outside emulator/test environments', () => {
    const prevVitest = process.env.VITEST;
    const prevNodeEnv = process.env.NODE_ENV;
    const prevEmu = process.env.FUNCTIONS_EMULATOR;
    try {
      delete process.env.VITEST;
      delete process.env.FUNCTIONS_EMULATOR;
      process.env.NODE_ENV = 'production';
      expect(() => new LocalEmulatorKeyWrapper()).toThrow();
    } finally {
      process.env.VITEST = prevVitest;
      process.env.NODE_ENV = prevNodeEnv;
      process.env.FUNCTIONS_EMULATOR = prevEmu;
    }
  });
});

describe('Username normalization & keyed HMAC lookup', () => {
  it('normalizes valid usernames and rejects whitespace', () => {
    expect(normalizeUsername('  Juan_Dela.Cruz  ')).toBe('juan_dela.cruz');
    expect(() => normalizeUsername('juan dela')).toThrow();
    expect(() => normalizeUsername('ab')).toThrow();
  });

  it('produces deterministic keyed HMAC tokens for exact-match lookup', async () => {
    const service = new EnvelopeEncryptionService(
      new LocalEmulatorKeyWrapper(),
      'v1',
    );
    const t1 = await service.computeLookupToken(normalizeUsername('JuanCruz'));
    const t2 = await service.computeLookupToken(normalizeUsername('juancruz'));
    expect(t1).toBe(t2);
    expect(t1).toHaveLength(64);
    expect(t1).not.toContain('juancruz');
  });
});
