from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import require_admin_permission, require_system_admin
from app.database.session import get_db
from app.models.base import (
    AccountStatus,
    ComplaintStatus,
    FirebaseSyncStatus,
    FirebaseSyncType,
    ServiceStatus,
    TicketStatus,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.schemas.admin_operations import (
    AccountRestrictionCreateRequest,
    AccountRestrictionRead,
    AdminComplaintPageRead,
    AdminComplaintRead,
    AdminComplaintUpdateRequest,
    AdminCustomerDetailRead,
    AdminCustomerPageRead,
    AdminReviewModerationRequest,
    AdminReviewPageRead,
    AdminReviewRead,
    AdminServiceDetailRead,
    AdminServiceModerationRequest,
    AdminServiceQueuePageRead,
    AdminSupportRequestCreateRequest,
    AdminSupportRequestItemRead,
    AdminSupportRequestPageRead,
    AdminSupportTicketPageRead,
    AdminSupportTicketRead,
    AdminSupportTicketUpdateRequest,
    AdminVendorApplicationDecisionRequest,
    AdminVendorApplicationDetailRead,
    AdminVendorApplicationQueuePageRead,
    AdminVerificationDecisionRequest,
    AdminVerificationDetailRead,
    AdminVerificationQueuePageRead,
    CustomerRecoveryResponse,
    RestrictionLiftRequest,
)
from app.schemas.firebase_sync import (
    FirebaseSyncBatchRetryRequest,
    FirebaseSyncBatchRetryResultRead,
    FirebaseSyncRecordPageRead,
    FirebaseSyncRecordRead,
    FirebaseSyncRetryRequest,
    FirebaseSyncRetryResultRead,
    ReconciliationBatchRequest,
    ReconciliationHistoryPageRead,
    ReconciliationReportRead,
)
from app.services.admin_authorization import AdminActor
from app.services.firebase_identity_service import (
    FirebaseIdentityService,
    PasswordResetDeliveryAdapter,
)
from app.services.firebase_sync_service import (
    FirebaseReconciliationService,
    FirebaseSyncService,
)
from app.services.super_admin_operations_service import SuperAdminOperationsService
from app.services.system_admin_service import SystemAdminService
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/admin", tags=["System Admin"])


def get_firebase_identity_service() -> FirebaseIdentityService:
    return FirebaseIdentityService()


def get_password_reset_delivery_adapter() -> PasswordResetDeliveryAdapter | None:
    return None


def get_system_admin_service(
    db: Session = Depends(get_db),
    identity: FirebaseIdentityService = Depends(get_firebase_identity_service),
    password_reset_adapter: PasswordResetDeliveryAdapter | None = Depends(
        get_password_reset_delivery_adapter
    ),
) -> SystemAdminService:
    return SystemAdminService(
        db,
        identity=identity,
        password_reset_adapter=password_reset_adapter,
    )


def get_super_admin_ops_service(
    db: Session = Depends(get_db),
) -> SuperAdminOperationsService:
    return SuperAdminOperationsService(db)


def get_firebase_sync_service(
    db: Session = Depends(get_db),
    identity: FirebaseIdentityService = Depends(get_firebase_identity_service),
) -> FirebaseSyncService:
    return FirebaseSyncService(db, identity=identity)


def get_firebase_reconciliation_service(
    db: Session = Depends(get_db),
    identity: FirebaseIdentityService = Depends(get_firebase_identity_service),
) -> FirebaseReconciliationService:
    return FirebaseReconciliationService(db, identity=identity)


SystemAdminDep = Annotated[AdminActor, Depends(require_system_admin)]
CustomerAdminDep = Annotated[
    AdminActor,
    Depends(require_admin_permission("manage_customers")),
]
RecoveryAdminDep = Annotated[
    AdminActor,
    Depends(require_admin_permission("customer_recovery")),
]
VerificationAdminDep = Annotated[
    AdminActor,
    Depends(require_admin_permission("review_verifications")),
]
VendorAdminDep = Annotated[
    AdminActor,
    Depends(require_admin_permission("review_vendor_applications")),
]
ServiceModAdminDep = Annotated[
    AdminActor,
    Depends(require_admin_permission("moderate_services")),
]
SupportAdminDep = Annotated[
    AdminActor,
    Depends(require_admin_permission("manage_support")),
]
ServiceDep = Annotated[SystemAdminService, Depends(get_system_admin_service)]


# ------------------------------------------------------------------
# A. Customer Management & Credential Recovery
# ------------------------------------------------------------------


@router.get("/customers", response_model=AdminCustomerPageRead)
def list_customers(
    actor: CustomerAdminDep,
    service: ServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    search: str | None = None,
    verification_status: VerificationStatus | None = Query(
        default=None, alias="verificationStatus"
    ),
    account_status: AccountStatus | None = Query(
        default=None, alias="accountStatus"
    ),
) -> AdminCustomerPageRead:
    return service.list_customers(
        actor,
        page=page,
        page_size=page_size,
        search=search,
        verification_status=verification_status,
        account_status=account_status,
    )


@router.get("/customers/{user_id}", response_model=AdminCustomerDetailRead)
def get_customer_detail(
    user_id: uuid.UUID,
    actor: CustomerAdminDep,
    service: ServiceDep,
) -> AdminCustomerDetailRead:
    return service.get_customer_detail(actor, user_id)


@router.post(
    "/customers/{user_id}/restrictions",
    response_model=AccountRestrictionRead,
)
def issue_customer_restriction(
    user_id: uuid.UUID,
    payload: AccountRestrictionCreateRequest,
    actor: CustomerAdminDep,
    service: ServiceDep,
) -> AccountRestrictionRead:
    return service.issue_customer_restriction(actor, user_id, payload)


@router.post(
    "/customers/{user_id}/restrictions/{restriction_id}/lift",
    response_model=AccountRestrictionRead,
)
def lift_customer_restriction(
    user_id: uuid.UUID,
    restriction_id: uuid.UUID,
    payload: RestrictionLiftRequest,
    actor: CustomerAdminDep,
    service: ServiceDep,
) -> AccountRestrictionRead:
    return service.lift_customer_restriction(actor, user_id, restriction_id, payload)


@router.post(
    "/customers/{user_id}/recovery",
    response_model=CustomerRecoveryResponse,
)
def trigger_customer_recovery(
    user_id: uuid.UUID,
    actor: RecoveryAdminDep,
    service: ServiceDep,
) -> CustomerRecoveryResponse:
    return service.trigger_customer_recovery(actor, user_id)


# ------------------------------------------------------------------
# B. Customer Verification Queue & Decision
# ------------------------------------------------------------------


@router.get("/verifications", response_model=AdminVerificationQueuePageRead)
def list_verifications(
    actor: VerificationAdminDep,
    service: ServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    status: VerificationStatus | None = None,
) -> AdminVerificationQueuePageRead:
    return service.list_verifications(
        actor,
        page=page,
        page_size=page_size,
        status=status,
    )


@router.get(
    "/verifications/{verification_id}",
    response_model=AdminVerificationDetailRead,
)
def get_verification_detail(
    verification_id: uuid.UUID,
    actor: VerificationAdminDep,
    service: ServiceDep,
) -> AdminVerificationDetailRead:
    return service.get_verification_detail(actor, verification_id)


@router.post(
    "/verifications/{verification_id}/decision",
    response_model=AdminVerificationDetailRead,
)
def decide_verification(
    verification_id: uuid.UUID,
    payload: AdminVerificationDecisionRequest,
    actor: VerificationAdminDep,
    service: ServiceDep,
) -> AdminVerificationDetailRead:
    return service.review_verification(actor, verification_id, payload)


# ------------------------------------------------------------------
# C. Vendor Application Queue & Provisioning
# ------------------------------------------------------------------


@router.get(
    "/vendor-applications",
    response_model=AdminVendorApplicationQueuePageRead,
)
def list_vendor_applications(
    actor: VendorAdminDep,
    service: ServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    status: VendorApplicationStatus | None = None,
) -> AdminVendorApplicationQueuePageRead:
    return service.list_vendor_applications(
        actor,
        page=page,
        page_size=page_size,
        status=status,
    )


@router.get(
    "/vendor-applications/{application_id}",
    response_model=AdminVendorApplicationDetailRead,
)
def get_vendor_application_detail(
    application_id: uuid.UUID,
    actor: VendorAdminDep,
    service: ServiceDep,
) -> AdminVendorApplicationDetailRead:
    return service.get_vendor_application_detail(actor, application_id)


@router.post(
    "/vendor-applications/{application_id}/decision",
    response_model=AdminVendorApplicationDetailRead,
)
def decide_vendor_application(
    application_id: uuid.UUID,
    payload: AdminVendorApplicationDecisionRequest,
    actor: VendorAdminDep,
    service: ServiceDep,
) -> AdminVendorApplicationDetailRead:
    return service.review_vendor_application(actor, application_id, payload)


# ------------------------------------------------------------------
# D. Service Listing Moderation
# ------------------------------------------------------------------


@router.get("/services", response_model=AdminServiceQueuePageRead)
def list_services_for_moderation(
    actor: ServiceModAdminDep,
    service: ServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    status: ServiceStatus | None = None,
    search: str | None = None,
) -> AdminServiceQueuePageRead:
    return service.list_services(
        actor,
        page=page,
        page_size=page_size,
        status=status,
        search=search,
    )


@router.get("/services/{service_id}", response_model=AdminServiceDetailRead)
def get_service_for_moderation(
    service_id: uuid.UUID,
    actor: ServiceModAdminDep,
    service: ServiceDep,
) -> AdminServiceDetailRead:
    return service.get_service_detail(actor, service_id)


@router.post(
    "/services/{service_id}/moderate",
    response_model=AdminServiceDetailRead,
)
def moderate_service_listing(
    service_id: uuid.UUID,
    payload: AdminServiceModerationRequest,
    actor: ServiceModAdminDep,
    service: ServiceDep,
) -> AdminServiceDetailRead:
    return service.moderate_service(actor, service_id, payload)


# ------------------------------------------------------------------
# E. Support Tickets, Complaints & Review Moderation
# ------------------------------------------------------------------


@router.get("/support-tickets", response_model=AdminSupportTicketPageRead)
def list_support_tickets(
    actor: SupportAdminDep,
    service: ServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    status: TicketStatus | None = None,
) -> AdminSupportTicketPageRead:
    return service.list_support_tickets(
        actor,
        page=page,
        page_size=page_size,
        status=status,
    )


@router.patch("/support-tickets/{ticket_id}", response_model=AdminSupportTicketRead)
def update_support_ticket(
    ticket_id: uuid.UUID,
    payload: AdminSupportTicketUpdateRequest,
    actor: SupportAdminDep,
    service: ServiceDep,
) -> AdminSupportTicketRead:
    return service.update_support_ticket(actor, ticket_id, payload)


@router.get("/complaints", response_model=AdminComplaintPageRead)
def list_complaints(
    actor: SupportAdminDep,
    service: ServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    status: ComplaintStatus | None = None,
) -> AdminComplaintPageRead:
    return service.list_complaints(
        actor,
        page=page,
        page_size=page_size,
        status=status,
    )


@router.patch("/complaints/{complaint_id}", response_model=AdminComplaintRead)
def update_complaint(
    complaint_id: uuid.UUID,
    payload: AdminComplaintUpdateRequest,
    actor: SupportAdminDep,
    service: ServiceDep,
) -> AdminComplaintRead:
    return service.update_complaint(actor, complaint_id, payload)


@router.get("/reviews", response_model=AdminReviewPageRead)
def list_reviews(
    actor: SupportAdminDep,
    service: ServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    is_published: bool | None = Query(default=None, alias="isPublished"),
) -> AdminReviewPageRead:
    return service.list_reviews(
        actor,
        page=page,
        page_size=page_size,
        is_published=is_published,
    )


@router.patch("/reviews/{review_id}", response_model=AdminReviewRead)
def moderate_review(
    review_id: uuid.UUID,
    payload: AdminReviewModerationRequest,
    actor: SupportAdminDep,
    service: ServiceDep,
) -> AdminReviewRead:
    return service.moderate_review(actor, review_id, payload)


@router.get("/support-requests", response_model=AdminSupportRequestPageRead)
def list_my_support_requests(
    actor: SystemAdminDep,
    ops_service: Annotated[
        SuperAdminOperationsService, Depends(get_super_admin_ops_service)
    ],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    status: TicketStatus | None = None,
) -> AdminSupportRequestPageRead:
    return ops_service.list_my_admin_support_requests(
        actor,
        page=page,
        page_size=page_size,
        status=status,
    )


@router.post("/support-requests", response_model=AdminSupportRequestItemRead)
def submit_support_request(
    payload: AdminSupportRequestCreateRequest,
    actor: SystemAdminDep,
    ops_service: Annotated[
        SuperAdminOperationsService, Depends(get_super_admin_ops_service)
    ],
) -> AdminSupportRequestItemRead:
    return ops_service.submit_admin_support_request(actor, payload)


# ------------------------------------------------------------------
# F. Durable Firebase Sync Retry & Reconciliation
# ------------------------------------------------------------------

SyncServiceDep = Annotated[FirebaseSyncService, Depends(get_firebase_sync_service)]
ReconcileServiceDep = Annotated[
    FirebaseReconciliationService, Depends(get_firebase_reconciliation_service)
]


@router.get("/sync-records", response_model=FirebaseSyncRecordPageRead)
def list_firebase_sync_records(
    actor: SystemAdminDep,
    sync_service: SyncServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    status: FirebaseSyncStatus | None = None,
    sync_type: FirebaseSyncType | None = Query(default=None, alias="syncType"),
    target_entity: str | None = Query(default=None, alias="targetEntity"),
    target_id: str | None = Query(default=None, alias="targetId"),
) -> FirebaseSyncRecordPageRead:
    return sync_service.list_sync_records_for_admin(
        actor,
        page=page,
        page_size=page_size,
        status=status,
        sync_type=sync_type,
        target_entity=target_entity,
        target_id=target_id,
    )


@router.get("/sync-records/{sync_id}", response_model=FirebaseSyncRecordRead)
def get_firebase_sync_record(
    sync_id: uuid.UUID,
    actor: SystemAdminDep,
    sync_service: SyncServiceDep,
) -> FirebaseSyncRecordRead:
    return sync_service.get_sync_record_for_admin(actor, sync_id)


@router.post("/sync-records/retry-due", response_model=FirebaseSyncBatchRetryResultRead)
def retry_due_firebase_syncs(
    actor: SystemAdminDep,
    sync_service: SyncServiceDep,
    payload: FirebaseSyncBatchRetryRequest | None = None,
) -> FirebaseSyncBatchRetryResultRead:
    req = payload or FirebaseSyncBatchRetryRequest()
    return sync_service.retry_due_records_for_admin(
        actor,
        limit=req.limit,
        force=req.force,
    )


@router.post("/sync-records/{sync_id}/retry", response_model=FirebaseSyncRetryResultRead)
def retry_firebase_sync_record(
    sync_id: uuid.UUID,
    actor: SystemAdminDep,
    sync_service: SyncServiceDep,
    payload: FirebaseSyncRetryRequest | None = None,
) -> FirebaseSyncRetryResultRead:
    req = payload or FirebaseSyncRetryRequest()
    return sync_service.retry_sync_record_for_admin(
        actor,
        sync_id,
        force=req.force,
    )


@router.post(
    "/reconciliation/users/{user_id}",
    response_model=ReconciliationReportRead,
)
def reconcile_user_firebase_state(
    user_id: uuid.UUID,
    actor: SystemAdminDep,
    reconcile_service: ReconcileServiceDep,
) -> ReconciliationReportRead:
    return reconcile_service.reconcile_user(actor, user_id)


@router.post("/reconciliation/run", response_model=ReconciliationReportRead)
def run_batch_firebase_reconciliation(
    actor: SystemAdminDep,
    reconcile_service: ReconcileServiceDep,
    payload: ReconciliationBatchRequest | None = None,
) -> ReconciliationReportRead:
    req = payload or ReconciliationBatchRequest()
    return reconcile_service.reconcile_batch(actor, limit=req.limit)


@router.get("/reconciliation/results", response_model=ReconciliationHistoryPageRead)
def list_reconciliation_results(
    actor: SystemAdminDep,
    reconcile_service: ReconcileServiceDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
) -> ReconciliationHistoryPageRead:
    return reconcile_service.list_reconciliation_results(
        actor,
        page=page,
        page_size=page_size,
    )
