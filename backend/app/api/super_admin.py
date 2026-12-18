import uuid
from datetime import date, datetime
from typing import Annotated

import firebase_admin
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from firebase_admin import auth as fb_auth
from sqlalchemy.orm import Session

from app.api.dependencies import get_payment_service
from app.database.session import get_db
from app.models.base import (
    AuditActionType,
    AuditSeverity,
    AuditStatus,
    AdminRoleType,
    FirebaseSyncStatus,
    FirebaseSyncType,
    PaymentStatus,
    PayoutStatus,
    RefundStatus,
    TicketStatus,
)
from app.schemas.super_admin import (
    AdminProvisionResult,
    AdminRecoveryResult,
    AdminRestoreRequest,
    AdminSoftDeleteRequest,
    AuditTrailPage,
    AuditTrailRead,
    SoftDeletedAdminPage,
    SoftDeletedAdminRead,
    SystemAdminCreate,
    SystemAdminPage,
    SystemAdminRead,
    SystemAdminUpdate,
)
from app.schemas.super_admin_operations import (
    SuperAdminFinancialOverviewRead,
    SuperAdminManualPayoutCompleteRequest,
    SuperAdminOverviewRead,
    SuperAdminPayoutMonitorItemRead,
    SuperAdminPayoutMonitorPageRead,
    SuperAdminRefundDecisionRequest,
    SuperAdminRefundItemRead,
    SuperAdminRefundPageRead,
    SuperAdminSupportRequestPageRead,
    SuperAdminSupportRequestRead,
    SuperAdminSupportRequestUpdateRequest,
    SuperAdminTransactionMonitorPageRead,
)
from app.schemas.firebase_sync import SuperAdminFirebaseSyncMonitorRead
from app.services.admin_authorization import AdminActor, AdminAuthorizationService
from app.services.admin_management_service import AdminManagementService
from app.services.super_admin_operations_service import SuperAdminOperationsService
from app.services.errors import (
    AdminModuleError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ProviderError,
    ValidationError,
)
from app.services.firebase_identity_service import FirebaseIdentityService
from app.services.firebase_sync_service import FirebaseSyncService
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/api/super-admin", tags=["Super Admin"])


def _initialize_firebase() -> None:
    if not firebase_admin._apps:
        FirebaseIdentityService().ensure_initialized()


def get_current_super_admin(
    authorization: Annotated[str | None, Header()] = None,
    db: Session = Depends(get_db),
) -> AdminActor:
    """Verify the Firebase ID token and re-check live SQL authorization state."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer token is required.",
        )

    token = authorization.removeprefix("Bearer ").strip()
    try:
        _initialize_firebase()
        decoded = fb_auth.verify_id_token(token)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    uid = str(decoded.get("uid") or "")
    try:
        return AdminAuthorizationService(db).resolve_active_super_admin(uid)
    except AuthorizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


def get_super_admin_service(
    db: Session = Depends(get_db),
) -> AdminManagementService:
    return AdminManagementService(db)


def get_super_admin_operations_service(
    db: Session = Depends(get_db),
) -> SuperAdminOperationsService:
    return SuperAdminOperationsService(db)


def install_super_admin_exception_handlers(app) -> None:
    """Map expected service failures onto explicit HTTP responses."""

    @app.exception_handler(NotFoundError)
    async def _not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ConflictError)
    async def _conflict(_: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(ValidationError)
    async def _invalid(_: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(AuthorizationError)
    async def _forbidden(_: Request, exc: AuthorizationError) -> JSONResponse:
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @app.exception_handler(ProviderError)
    async def _provider(_: Request, exc: ProviderError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(AdminModuleError)
    async def _module(_: Request, exc: AdminModuleError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})


AdminDependency = Annotated[AdminActor, Depends(get_current_super_admin)]
ServiceDependency = Annotated[AdminManagementService, Depends(get_super_admin_service)]


@router.get("/administrators", response_model=SystemAdminPage)
def list_administrators(
    actor: AdminDependency,
    service: ServiceDependency,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    search: str | None = None,
    include_deleted: bool = Query(default=False, alias="includeDeleted"),
    role: AdminRoleType | None = None,
) -> SystemAdminPage:
    return service.list_administrators(
        actor,
        page=page,
        page_size=page_size,
        search=search,
        include_deleted=include_deleted,
        role=role,
    )


@router.post(
    "/administrators",
    response_model=AdminProvisionResult,
    status_code=status.HTTP_201_CREATED,
)
def create_system_admin(
    payload: SystemAdminCreate,
    actor: AdminDependency,
    service: ServiceDependency,
) -> AdminProvisionResult:
    return service.create_system_admin(actor, payload)


@router.get("/administrators/{admin_id}", response_model=SystemAdminRead)
def get_administrator(
    admin_id: uuid.UUID,
    actor: AdminDependency,
    service: ServiceDependency,
) -> SystemAdminRead:
    return service.get_administrator(actor, admin_id)


@router.patch("/administrators/{admin_id}", response_model=SystemAdminRead)
def update_system_admin(
    admin_id: uuid.UUID,
    payload: SystemAdminUpdate,
    actor: AdminDependency,
    service: ServiceDependency,
) -> SystemAdminRead:
    return service.update_system_admin(actor, admin_id, payload)


@router.post(
    "/administrators/{admin_id}/recovery",
    response_model=AdminRecoveryResult,
)
def initiate_account_recovery(
    admin_id: uuid.UUID,
    actor: AdminDependency,
    service: ServiceDependency,
) -> AdminRecoveryResult:
    return service.initiate_account_recovery(actor, admin_id)


@router.post(
    "/administrators/{admin_id}/soft-delete",
    response_model=SoftDeletedAdminRead,
)
def soft_delete_system_admin(
    admin_id: uuid.UUID,
    payload: AdminSoftDeleteRequest,
    actor: AdminDependency,
    service: ServiceDependency,
) -> SoftDeletedAdminRead:
    return service.soft_delete_system_admin(actor, admin_id, payload.reason)


@router.get("/soft-deleted-admins", response_model=SoftDeletedAdminPage)
def list_soft_deleted_admins(
    actor: AdminDependency,
    service: ServiceDependency,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    search: str | None = None,
    include_restored: bool = Query(default=False, alias="includeRestored"),
) -> SoftDeletedAdminPage:
    return service.list_soft_deleted(
        actor,
        page=page,
        page_size=page_size,
        search=search,
        include_restored=include_restored,
    )


@router.get(
    "/soft-deleted-admins/{record_id}",
    response_model=SoftDeletedAdminRead,
)
def get_soft_deleted_admin(
    record_id: uuid.UUID,
    actor: AdminDependency,
    service: ServiceDependency,
) -> SoftDeletedAdminRead:
    return service.get_soft_deleted(actor, record_id)


@router.post(
    "/soft-deleted-admins/{record_id}/restore",
    response_model=SystemAdminRead,
)
def restore_system_admin(
    record_id: uuid.UUID,
    actor: AdminDependency,
    service: ServiceDependency,
    _payload: AdminRestoreRequest | None = None,
) -> SystemAdminRead:
    return service.restore_system_admin(actor, record_id)


@router.get("/audit-trail", response_model=AuditTrailPage)
def list_audit_trail(
    actor: AdminDependency,
    service: ServiceDependency,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    user: str | None = None,
    start_date: datetime | None = Query(default=None, alias="startDate"),
    end_date: datetime | None = Query(default=None, alias="endDate"),
    audit_status: AuditStatus | None = Query(default=None, alias="status"),
    action_type: AuditActionType | None = Query(default=None, alias="actionType"),
    severity: AuditSeverity | None = None,
    actor_role: str | None = Query(default=None, alias="actorRole"),
    target_entity: str | None = Query(default=None, alias="targetEntity"),
    target_id: str | None = Query(default=None, alias="targetId"),
) -> AuditTrailPage:
    return service.list_audit_trail(
        actor,
        page=page,
        page_size=page_size,
        user=user,
        start_date=start_date,
        end_date=end_date,
        status=audit_status,
        action_type=action_type,
        severity=severity,
        actor_role=actor_role,
        target_entity=target_entity,
        target_id=target_id,
    )


@router.get("/audit-trail/{audit_id}", response_model=AuditTrailRead)
def get_audit_record(
    audit_id: uuid.UUID,
    actor: AdminDependency,
    service: ServiceDependency,
) -> AuditTrailRead:
    return service.get_audit_record(actor, audit_id)


@router.get("/me")
def get_current_admin_profile(actor: AdminDependency) -> dict[str, str]:
    return {
        "adminId": str(actor.admin_id),
        "userId": str(actor.user_id),
        "name": actor.user_name,
        "email": actor.email,
        "role": actor.role.value,
    }


OpsServiceDependency = Annotated[
    SuperAdminOperationsService, Depends(get_super_admin_operations_service)
]


@router.get("/overview", response_model=SuperAdminOverviewRead)
def get_operational_overview(
    actor: AdminDependency,
    service: OpsServiceDependency,
) -> SuperAdminOverviewRead:
    return service.get_operational_overview(actor)


@router.get("/financial-overview", response_model=SuperAdminFinancialOverviewRead)
def get_financial_overview(
    actor: AdminDependency,
    service: OpsServiceDependency,
    start_date: date | None = Query(default=None, alias="startDate"),
    end_date: date | None = Query(default=None, alias="endDate"),
    vendor_id: uuid.UUID | None = Query(default=None, alias="vendorId"),
    payment_status: PaymentStatus | None = Query(default=None, alias="paymentStatus"),
) -> SuperAdminFinancialOverviewRead:
    return service.get_financial_overview(
        actor,
        start_date=start_date,
        end_date=end_date,
        vendor_id=vendor_id,
        payment_status=payment_status,
    )


@router.get("/financial-overview/export.csv")
def export_financial_overview_csv(
    actor: AdminDependency,
    service: OpsServiceDependency,
    start_date: date | None = Query(default=None, alias="startDate"),
    end_date: date | None = Query(default=None, alias="endDate"),
    vendor_id: uuid.UUID | None = Query(default=None, alias="vendorId"),
    payment_status: PaymentStatus | None = Query(default=None, alias="paymentStatus"),
) -> Response:
    csv_body = service.export_financial_report_csv(
        actor,
        start_date=start_date,
        end_date=end_date,
        vendor_id=vendor_id,
        payment_status=payment_status,
    )
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="handaan_financial_report.csv"'
        },
    )


@router.get("/transactions", response_model=SuperAdminTransactionMonitorPageRead)
def list_monitored_transactions(
    actor: AdminDependency,
    service: OpsServiceDependency,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    payment_status: PaymentStatus | None = Query(default=None, alias="paymentStatus"),
    search: str | None = None,
    start_date: date | None = Query(default=None, alias="startDate"),
    end_date: date | None = Query(default=None, alias="endDate"),
    vendor_id: uuid.UUID | None = Query(default=None, alias="vendorId"),
) -> SuperAdminTransactionMonitorPageRead:
    return service.list_transactions(
        actor,
        page=page,
        page_size=page_size,
        payment_status=payment_status,
        search=search,
        start_date=start_date,
        end_date=end_date,
        vendor_id=vendor_id,
    )


@router.get("/payouts", response_model=SuperAdminPayoutMonitorPageRead)
def list_monitored_payouts(
    actor: AdminDependency,
    service: OpsServiceDependency,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    payout_status: PayoutStatus | None = Query(default=None, alias="payoutStatus"),
    vendor_id: uuid.UUID | None = Query(default=None, alias="vendorId"),
) -> SuperAdminPayoutMonitorPageRead:
    return service.list_payouts(
        actor,
        page=page,
        page_size=page_size,
        payout_status=payout_status,
        vendor_id=vendor_id,
    )


@router.post(
    "/payouts/{payout_id}/complete",
    response_model=SuperAdminPayoutMonitorItemRead,
)
def complete_manual_payout(
    payout_id: uuid.UUID,
    payload: SuperAdminManualPayoutCompleteRequest,
    actor: AdminDependency,
    payment_service: Annotated[PaymentService, Depends(get_payment_service)],
) -> SuperAdminPayoutMonitorItemRead:
    return payment_service.complete_manual_payout(
        actor,
        payout_id,
        payout_reference=payload.payout_reference,
        disbursed_at=payload.disbursed_at,
        admin_notes=payload.admin_notes,
        confirmed=payload.confirmed,
    )


@router.get("/refunds", response_model=SuperAdminRefundPageRead)
def list_refund_requests(
    actor: AdminDependency,
    payment_service: Annotated[PaymentService, Depends(get_payment_service)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    refund_status: RefundStatus | None = Query(default=None, alias="refundStatus"),
) -> SuperAdminRefundPageRead:
    return payment_service.list_super_admin_refunds(
        actor,
        refund_status=refund_status,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/refunds/{refund_id}/decision",
    response_model=SuperAdminRefundItemRead,
)
def decide_refund_request(
    refund_id: uuid.UUID,
    payload: SuperAdminRefundDecisionRequest,
    actor: AdminDependency,
    payment_service: Annotated[PaymentService, Depends(get_payment_service)],
) -> SuperAdminRefundItemRead:
    return payment_service.decide_refund_request(
        actor,
        refund_id,
        approve=payload.approve,
        decision_reason=payload.decision_reason,
    )


@router.get("/support-requests", response_model=SuperAdminSupportRequestPageRead)
def list_admin_support_requests(
    actor: AdminDependency,
    service: OpsServiceDependency,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    ticket_status: TicketStatus | None = Query(default=None, alias="status"),
) -> SuperAdminSupportRequestPageRead:
    return service.list_super_admin_support_requests(
        actor,
        page=page,
        page_size=page_size,
        status=ticket_status,
    )


@router.patch(
    "/support-requests/{request_id}",
    response_model=SuperAdminSupportRequestRead,
)
def update_admin_support_request(
    request_id: uuid.UUID,
    payload: SuperAdminSupportRequestUpdateRequest,
    actor: AdminDependency,
    service: OpsServiceDependency,
) -> SuperAdminSupportRequestRead:
    return service.update_support_request(actor, request_id, payload)


@router.get("/firebase-sync", response_model=SuperAdminFirebaseSyncMonitorRead)
def monitor_firebase_sync_status(
    actor: AdminDependency,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    sync_status: FirebaseSyncStatus | None = Query(default=None, alias="status"),
    sync_type: FirebaseSyncType | None = Query(default=None, alias="syncType"),
) -> SuperAdminFirebaseSyncMonitorRead:
    return FirebaseSyncService(
        db, identity=FirebaseIdentityService()
    ).list_sanitized_monitor_for_super_admin(
        actor,
        page=page,
        page_size=page_size,
        status=sync_status,
        sync_type=sync_type,
    )
