import { describe, expect, it } from 'vitest';
import type * as admin from 'firebase-admin';
import type { CallableRequest } from 'firebase-functions/v2/https';
import {
  generateSecureInvitationToken,
  hashInvitationToken,
  requireAuthorizedAdmin,
} from '../security/admin_auth';

function createMockApp(adminDocs: Record<string, Record<string, unknown> | null>) {
  return {
    firestore: () => ({
      collection: (name: string) => ({
        doc: (id: string) => ({
          get: async () => {
            const data = name === 'administrators' ? adminDocs[id] : null;
            return {
              exists: Boolean(data),
              data: () => data ?? undefined,
            };
          },
        }),
      }),
    }),
  } as unknown as admin.app.App;
}

describe('requireAuthorizedAdmin', () => {
  it('rejects unauthenticated requests', async () => {
    const app = createMockApp({});
    await expect(
      requireAuthorizedAdmin(app, { auth: undefined } as CallableRequest<unknown>),
    ).rejects.toThrow('Administrator authentication is required.');
  });

  it('rejects ordinary customers without adminRole claim', async () => {
    const app = createMockApp({});
    const req = {
      auth: { uid: 'cust-1', token: {} },
    } as unknown as CallableRequest<unknown>;

    await expect(requireAuthorizedAdmin(app, req)).rejects.toThrow(
      'Administrator privileges are required',
    );
  });

  it('rejects suspended administrators even if custom claim is still present', async () => {
    const app = createMockApp({
      'sys-1': {
        uid: 'sys-1',
        email: 'sys@handaan.ph',
        firstName: 'Sys',
        surname: 'Admin',
        role: 'system_admin',
        status: 'suspended',
        permissions: ['review_verifications'],
      },
    });
    const req = {
      auth: { uid: 'sys-1', token: { adminRole: 'system_admin' } },
    } as unknown as CallableRequest<unknown>;

    await expect(requireAuthorizedAdmin(app, req)).rejects.toThrow(
      'Your administrator account is currently suspended.',
    );
  });

  it('rejects System Admin attempting a Super Admin-only operation', async () => {
    const app = createMockApp({
      'sys-1': {
        uid: 'sys-1',
        email: 'sys@handaan.ph',
        firstName: 'Sys',
        surname: 'Admin',
        role: 'system_admin',
        status: 'active',
        permissions: ['review_verifications', 'review_vendor_applications'],
      },
    });
    const req = {
      auth: { uid: 'sys-1', token: { adminRole: 'system_admin' } },
    } as unknown as CallableRequest<unknown>;

    await expect(
      requireAuthorizedAdmin(app, req, { requiredRole: 'super_admin' }),
    ).rejects.toThrow('This operation requires super_admin privileges.');
  });

  it('allows active System Admin with matching permission and denies Super Admin confidential KYC/vendor access', async () => {
    const app = createMockApp({
      'sys-1': {
        uid: 'sys-1',
        email: 'sys@handaan.ph',
        firstName: 'Sys',
        surname: 'Admin',
        role: 'system_admin',
        status: 'active',
        permissions: ['review_verifications', 'review_vendor_applications'],
      },
      'sup-1': {
        uid: 'sup-1',
        email: 'super@handaan.ph',
        firstName: 'Super',
        surname: 'Admin',
        role: 'super_admin',
        status: 'active',
        permissions: ['manage_admins', 'review_verifications', 'review_vendor_applications'],
      },
    });

    const sysReq = {
      auth: { uid: 'sys-1', token: { adminRole: 'system_admin' } },
    } as unknown as CallableRequest<unknown>;

    const sysCtx = await requireAuthorizedAdmin(app, sysReq, {
      requiredPermission: 'review_verifications',
    });
    expect(sysCtx.role).toBe('system_admin');

    const supReq = {
      auth: { uid: 'sup-1', token: { adminRole: 'super_admin' } },
    } as unknown as CallableRequest<unknown>;

    const supCtx = await requireAuthorizedAdmin(app, supReq, {
      requiredRole: 'super_admin',
      requiredPermission: 'manage_admins',
    });
    expect(supCtx.role).toBe('super_admin');

    await expect(
      requireAuthorizedAdmin(app, supReq, {
        requiredPermission: 'review_verifications',
      }),
    ).rejects.toThrow('Super Admins cannot access confidential');

    await expect(
      requireAuthorizedAdmin(app, supReq, {
        requiredPermission: 'review_vendor_applications',
      }),
    ).rejects.toThrow('Super Admins cannot access confidential');

    const limitedApp = createMockApp({
      'sys-2': {
        uid: 'sys-2',
        email: 'sys2@handaan.ph',
        firstName: 'Limited',
        surname: 'Admin',
        role: 'system_admin',
        status: 'active',
        permissions: ['review_verifications'],
      },
    });
    const limitedReq = {
      auth: { uid: 'sys-2', token: { adminRole: 'system_admin' } },
    } as unknown as CallableRequest<unknown>;

    await expect(
      requireAuthorizedAdmin(limitedApp, limitedReq, {
        requiredPermission: 'review_vendor_applications',
      }),
    ).rejects.toThrow('Missing required administrative permission');
  });
});

describe('Invitation token security', () => {
  it('generates unique high-entropy tokens and deterministic SHA-256 hashes', () => {
    const t1 = generateSecureInvitationToken();
    const t2 = generateSecureInvitationToken();
    expect(t1).not.toBe(t2);
    expect(hashInvitationToken(t1)).toBe(hashInvitationToken(t1));
    expect(hashInvitationToken(t1)).toHaveLength(64);
  });
});
