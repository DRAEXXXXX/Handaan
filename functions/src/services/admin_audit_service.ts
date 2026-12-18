import * as crypto from 'node:crypto';
import * as admin from 'firebase-admin';
import { AdminRole } from '../security/admin_auth';

export interface AuditLogInput {
  actingAdminUid: string;
  actingAdminRole: AdminRole | 'system';
  actionPerformed: string;
  targetRecordId: string;
  targetRecordType:
    | 'admin_invitation'
    | 'administrator'
    | 'customer_verification'
    | 'vendor_application';
  previousStatus: string;
  newStatus: string;
  reason?: string;
}

/**
 * Centralized backend-only audit logger writing immutable entries to `admin_audit_logs`.
 */
export class AdminAuditService {
  constructor(private readonly db: admin.firestore.Firestore) {}

  async record(input: AuditLogInput): Promise<string> {
    const auditLogId = crypto.randomUUID();
    await this.db.collection('admin_audit_logs').doc(auditLogId).set({
      auditLogId,
      actingAdminUid: input.actingAdminUid,
      actingAdminRole: input.actingAdminRole,
      actionPerformed: input.actionPerformed,
      targetRecordId: input.targetRecordId,
      targetRecordType: input.targetRecordType,
      previousStatus: input.previousStatus,
      newStatus: input.newStatus,
      reason: input.reason?.trim() ?? '',
      timestamp: admin.firestore.FieldValue.serverTimestamp(),
    });
    return auditLogId;
  }
}
