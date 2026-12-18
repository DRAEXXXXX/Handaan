from __future__ import annotations

import inspect
from typing import Annotated

import firebase_admin
from fastapi import Depends, Header, HTTPException, Request, status
from firebase_admin import auth as fb_auth
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import select

from app.database.session import get_db
from app.models.base import AccountStatus, VerificationStatus
from app.models.identity import User
from app.models.vendors import VendorProfile
from app.services.ai_discovery_service import AiDiscoveryService
from app.services.admin_authorization import AdminActor, AdminAuthorizationService
from app.services.errors import AuthorizationError
from app.services.firebase_identity_service import FirebaseIdentityService
from app.services.marketplace_workflow_service import (
    MarketplaceWorkflowService,
    find_active_booking_hold,
)
from app.services.messaging_service import ConversationService, MessageService
from app.services.notification_service import NotificationService
from app.services.reviews_support_service import ReviewService, SupportService
from app.services.payment_service import PaymentService
from app.services.push_notification_adapter import (
    FirebaseMessagingAdapter,
    PushNotificationAdapter,
)
from app.services.slm_adapter import (
    HttpOpenSourceSlmAdapter,
    SlmDiscoveryAdapter,
)
from app.services.xendit_gateway import PaymentGatewayAdapter, get_xendit_gateway


def _ensure_firebase_initialized() -> None:
    if not firebase_admin._apps:
        FirebaseIdentityService().ensure_initialized()


def verify_firebase_bearer_token(
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """Verify Firebase Bearer ID token and return the caller's Firebase UID."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer token is required.",
        )

    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer token is required.",
        )

    try:
        _ensure_firebase_initialized()
        decoded = fb_auth.verify_id_token(token)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    uid = str(decoded.get("uid") or "").strip()
    if not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing user identity.",
        )
    return uid


def get_current_user(
    firebase_uid: Annotated[str, Depends(verify_firebase_bearer_token)],
    db: Session = Depends(get_db),
) -> User:
    """Load the active SQL User associated with the verified Firebase UID."""
    stmt = (
        select(User)
        .options(
            selectinload(User.customer_profile),
            selectinload(User.vendor_profile),
            selectinload(User.administrator),
        )
        .where(User.firebase_uid == firebase_uid)
    )
    user = db.scalar(stmt)
    if user is None or user.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not provisioned or has been removed.",
        )
    if user.account_status in {AccountStatus.SUSPENDED, AccountStatus.DEACTIVATED}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is suspended or deactivated.",
        )
    return user


def require_verified_customer(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Enforce non-admin verified customer status for inquiries, bookings, and checkout."""
    if current_user.administrator is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative accounts cannot submit customer inquiries or bookings.",
        )
    if (
        current_user.account_status != AccountStatus.ACTIVE
        or current_user.customer_profile is None
        or current_user.customer_profile.verification_status != VerificationStatus.APPROVED
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Approved account verification is required for customer booking actions.",
        )
    return current_user


def require_booking_eligible_customer(
    current_user: Annotated[User, Depends(require_verified_customer)],
    db: Session = Depends(get_db),
) -> User:
    """Block new inquiries and bookings when an active BOOKING_HOLD restriction exists."""
    if find_active_booking_hold(db, current_user.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account currently has an active booking hold and cannot create new inquiries or bookings.",
        )
    return current_user


def require_approved_vendor(
    current_user: Annotated[User, Depends(get_current_user)],
) -> tuple[User, VendorProfile]:
    """Enforce active approved vendor profile for Vendor Portal routes."""
    if current_user.administrator is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative accounts cannot access vendor portal operations.",
        )
    vendor = current_user.vendor_profile
    if (
        current_user.account_status != AccountStatus.ACTIVE
        or vendor is None
        or not vendor.is_active
        or vendor.deleted_at is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An active approved vendor profile is required.",
        )
    return current_user, vendor


def require_system_admin(
    firebase_uid: Annotated[str, Depends(verify_firebase_bearer_token)],
    db: Session = Depends(get_db),
) -> AdminActor:
    """Verify active SQL System Admin identity; strictly excludes Super Admins."""
    try:
        return AdminAuthorizationService(db).resolve_active_system_admin(firebase_uid)
    except AuthorizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


def require_admin_permission(permission: str):
    """Dependency factory enforcing an active System Admin holds a specific permission."""

    def _dependency(
        firebase_uid: Annotated[str, Depends(verify_firebase_bearer_token)],
        db: Session = Depends(get_db),
    ) -> AdminActor:
        try:
            return AdminAuthorizationService(db).resolve_active_system_admin(
                firebase_uid,
                required_permission=permission,
            )
        except AuthorizationError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc

    return _dependency


def require_super_admin(
    firebase_uid: Annotated[str, Depends(verify_firebase_bearer_token)],
    db: Session = Depends(get_db),
) -> AdminActor:
    """Verify active SQL Super Admin identity; strictly excludes System Admins."""
    try:
        return AdminAuthorizationService(db).resolve_active_super_admin(firebase_uid)
    except AuthorizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


def get_optional_current_user(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    db: Session = Depends(get_db),
) -> User | None:
    """Resolve active SQL User when a Bearer token is sent; allow anonymous guests."""
    if authorization is None or not authorization.strip():
        return None
    verifier = request.app.dependency_overrides.get(
        verify_firebase_bearer_token,
        verify_firebase_bearer_token,
    )
    if len(inspect.signature(verifier).parameters) == 0:
        firebase_uid = verifier()
    else:
        firebase_uid = verifier(authorization)
    return get_current_user(firebase_uid=firebase_uid, db=db)


def get_push_notification_adapter() -> PushNotificationAdapter:
    return FirebaseMessagingAdapter()


def get_notification_service(
    db: Session = Depends(get_db),
    push_adapter: PushNotificationAdapter = Depends(get_push_notification_adapter),
) -> NotificationService:
    return NotificationService(db, push_adapter=push_adapter)


def get_conversation_service(
    db: Session = Depends(get_db),
) -> ConversationService:
    return ConversationService(db)


def get_message_service(
    db: Session = Depends(get_db),
    push_adapter: PushNotificationAdapter = Depends(get_push_notification_adapter),
) -> MessageService:
    return MessageService(db, push_adapter=push_adapter)


def get_review_service(
    db: Session = Depends(get_db),
    push_adapter: PushNotificationAdapter = Depends(get_push_notification_adapter),
) -> ReviewService:
    return ReviewService(db, push_adapter=push_adapter)


def get_support_service(
    db: Session = Depends(get_db),
) -> SupportService:
    return SupportService(db)


def get_workflow_service(
    db: Session = Depends(get_db),
    push_adapter: PushNotificationAdapter = Depends(get_push_notification_adapter),
) -> MarketplaceWorkflowService:
    return MarketplaceWorkflowService(db, push_adapter=push_adapter)


def get_payment_service(
    db: Session = Depends(get_db),
    gateway: PaymentGatewayAdapter = Depends(get_xendit_gateway),
    push_adapter: PushNotificationAdapter = Depends(get_push_notification_adapter),
) -> PaymentService:
    return PaymentService(db, gateway=gateway, push_adapter=push_adapter)


def get_slm_discovery_adapter() -> SlmDiscoveryAdapter:
    return HttpOpenSourceSlmAdapter()


def get_ai_discovery_service(
    db: Session = Depends(get_db),
    adapter: SlmDiscoveryAdapter = Depends(get_slm_discovery_adapter),
) -> AiDiscoveryService:
    return AiDiscoveryService(db, adapter=adapter)
