from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.administration import AccountRestriction
from app.models.base import (
    AccountStatus,
    AuditActionType,
    AuditSeverity,
    ComplaintStatus,
    FirebaseSyncType,
    NotificationType,
    RestrictionType,
    ReviewDecision,
    ServiceStatus,
    TicketStatus,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.models.communications import Notification
from app.models.identity import CustomerProfile
from app.models.marketplace import ServiceModerationReview
from app.models.vendors import VendorProfile, VendorReview
from app.models.verification import VerificationReview
from app.repositories.admin_operations_repository import AdminOperationsRepository
from app.schemas.admin_operations import (
    AccountRestrictionCreateRequest,
    AccountRestrictionRead,
    AdminComplaintPageRead,
    AdminComplaintRead,
    AdminComplaintUpdateRequest,
    AdminCustomerDetailRead,
    AdminCustomerPageRead,
    AdminCustomerSummaryRead,
    AdminReviewModerationRequest,
    AdminReviewPageRead,
    AdminReviewRead,
    AdminServiceDetailRead,
    AdminServiceModerationRequest,
    AdminServiceQueueItemRead,
    AdminServiceQueuePageRead,
    AdminSupportTicketPageRead,
    AdminSupportTicketRead,
    AdminSupportTicketUpdateRequest,
    AdminVendorApplicationDecisionRequest,
    AdminVendorApplicationDetailRead,
    AdminVendorApplicationQueueItemRead,
    AdminVendorApplicationQueuePageRead,
    AdminVerificationDecisionRequest,
    AdminVerificationDetailRead,
    AdminVerificationQueueItemRead,
    AdminVerificationQueuePageRead,
    CustomerRecoveryResponse,
    RestrictionLiftRequest,
    ServiceModerationHistoryRead,
    VendorBusinessDetailsRead,
    VendorContactRead,
    VendorPayoutSummaryRead,
    VendorPermitRead,
    VendorReviewHistoryRead,
    VerificationAddressRead,
    VerificationContactRead,
    VerificationDocumentRead,
    VerificationReviewHistoryRead,
)
from app.services.admin_authorization import AdminActor, AdminAuthorizationService
from app.services.audit_trail_service import AuditTrailService
from app.services.errors import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ProviderError,
    ValidationError,
)
from app.services.firebase_identity_service import (
    FirebaseIdentityService,
    IdentityProviderError,
    PasswordResetDeliveryAdapter,
)
from app.services.firebase_sync_service import FirebaseSyncService
from app.services.rating_aggregation_service import RatingAggregationService


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _map_review_action(action: str) -> tuple[ReviewDecision, VerificationStatus, VendorApplicationStatus, bool]:
    if action == "mark_under_review":
        return (
            ReviewDecision.UNDER_REVIEW,
            VerificationStatus.UNDER_REVIEW,
            VendorApplicationStatus.UNDER_REVIEW,
            False,
        )
    if action == "approve":
        return (
            ReviewDecision.APPROVED,
            VerificationStatus.APPROVED,
            VendorApplicationStatus.APPROVED,
            False,
        )
    if action == "reject":
        return (
            ReviewDecision.REJECTED,
            VerificationStatus.REJECTED,
            VendorApplicationStatus.REJECTED,
            True,
        )
    if action == "request_additional_info":
        return (
            ReviewDecision.REQUIRES_ADDITIONAL_INFORMATION,
            VerificationStatus.REQUIRES_ADDITIONAL_INFORMATION,
            VendorApplicationStatus.REQUIRES_ADDITIONAL_INFORMATION,
            True,
        )
    raise ValidationError("Invalid review decision action.")


class SystemAdminService:
    """Canonical System Administrator operations backed by SQL + Firebase/Firestore sync."""

    def __init__(
        self,
        session: Session,
        identity: FirebaseIdentityService | Any | None = None,
        password_reset_adapter: PasswordResetDeliveryAdapter | None = None,
    ) -> None:
        self._session = session
        self._repo = AdminOperationsRepository(session)
        self._auth = AdminAuthorizationService(session)
        self._audit = AuditTrailService(session)
        self._identity = identity or FirebaseIdentityService()
        self._password_reset_adapter = password_reset_adapter
        self._sync = FirebaseSyncService(session, identity=self._identity)

    # ------------------------------------------------------------------
    # A. Customer Management & Credential Recovery
    # ------------------------------------------------------------------

    def list_customers(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        verification_status: VerificationStatus | None = None,
        account_status: AccountStatus | None = None,
    ) -> AdminCustomerPageRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_customers")
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        users, total = self._repo.list_customers(
            page=page,
            page_size=page_size,
            search=search,
            verification_status=verification_status,
            account_status=account_status,
        )
        items = [
            AdminCustomerSummaryRead(
                user_id=u.id,
                email=u.email,
                username=u.username,
                full_name=u.full_name,
                account_status=u.account_status,
                verification_status=(
                    u.customer_profile.verification_status
                    if u.customer_profile
                    else VerificationStatus.UNVERIFIED
                ),
                is_approved_vendor=bool(
                    u.vendor_profile is not None and u.vendor_profile.is_active
                ),
                active_restrictions_count=sum(1 for r in u.restrictions if r.is_active),
                bookings_count=len(u.customer_bookings),
                created_at=u.created_at,
            )
            for u in users
        ]
        return AdminCustomerPageRead(
            items=items,
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def get_customer_detail(
        self,
        actor: AdminActor,
        user_id: uuid.UUID,
    ) -> AdminCustomerDetailRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_customers")
        user = self._repo.get_customer_detail(user_id)
        if user is None or user.administrator is not None:
            raise NotFoundError("Customer account not found.")

        latest_ver = (
            max(user.verifications, key=lambda v: v.created_at)
            if user.verifications
            else None
        )
        reviews = (
            sorted(latest_ver.reviews, key=lambda r: r.reviewed_at, reverse=True)
            if latest_ver
            else []
        )
        return AdminCustomerDetailRead(
            user_id=user.id,
            email=user.email,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            account_status=user.account_status,
            email_verified=user.email_verified,
            phone_verified=user.phone_verified,
            verification_status=(
                user.customer_profile.verification_status
                if user.customer_profile
                else VerificationStatus.UNVERIFIED
            ),
            is_approved_vendor=bool(
                user.vendor_profile is not None and user.vendor_profile.is_active
            ),
            bookings_count=len(user.customer_bookings),
            inquiries_count=len(user.inquiries),
            latest_verification_id=latest_ver.id if latest_ver else None,
            verification_history=[
                VerificationReviewHistoryRead.model_validate(rev) for rev in reviews
            ],
            restrictions=[
                AccountRestrictionRead.model_validate(r)
                for r in sorted(user.restrictions, key=lambda x: x.starts_at, reverse=True)
            ],
            created_at=user.created_at,
        )

    def issue_customer_restriction(
        self,
        actor: AdminActor,
        user_id: uuid.UUID,
        payload: AccountRestrictionCreateRequest,
    ) -> AccountRestrictionRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_customers")
        user = self._repo.get_customer_detail(user_id)
        if user is None or user.administrator is not None:
            raise NotFoundError("Customer account not found.")
        if user.id == actor.user_id:
            raise AuthorizationError("Administrators cannot issue restrictions on themselves.")

        reason = payload.reason.strip()
        restriction = AccountRestriction(
            user_id=user.id,
            issued_by_admin_id=actor.admin_id,
            restriction_type=payload.restriction_type,
            reason=reason,
            starts_at=_utc_now(),
            ends_at=payload.ends_at,
            is_active=True,
        )
        self._session.add(restriction)
        self._session.flush()

        prev_status = user.account_status
        sync_record = None
        if payload.restriction_type in {
            RestrictionType.SUSPENSION,
            RestrictionType.PERMANENT_BAN,
        }:
            user.account_status = AccountStatus.SUSPENDED
            if user.firebase_uid:
                sync_record = self._sync.enqueue_in_transaction(
                    sync_type=FirebaseSyncType.USER_DISABLED_STATE,
                    target_entity="user",
                    target_id=str(user.id),
                    user_id=user.id,
                    firebase_uid=user.firebase_uid,
                    idempotency_key=(
                        f"user_disabled_state:restriction:{restriction.id}:disabled"
                    ),
                    desired_state="disabled",
                    requested_by_admin_id=actor.admin_id,
                )

        self._session.add(
            Notification(
                user_id=user.id,
                notification_type=NotificationType.ADMIN_NOTICE,
                title=f"Account {payload.restriction_type.value.replace('_', ' ').title()}",
                body=reason,
                reference_entity="account_restriction",
                reference_id=str(restriction.id),
            )
        )
        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_MANAGEMENT,
            severity=AuditSeverity.HIGH,
            description=f"Issued customer restriction ({payload.restriction_type.value}).",
            target_entity="user",
            target_id=str(user.id),
            metadata={
                "restrictionId": str(restriction.id),
                "restrictionType": payload.restriction_type.value,
                "previousAccountStatus": prev_status.value,
                "newAccountStatus": user.account_status.value,
            },
        )
        self._session.commit()
        restriction_id_saved = restriction.id

        if sync_record is not None:
            self._sync.execute_sync_record(
                sync_record.id,
                actor=actor,
                is_retry=False,
                force=True,
            )

        refreshed = self._repo.get_restriction(restriction_id_saved)
        assert refreshed is not None
        return AccountRestrictionRead.model_validate(refreshed)

    def lift_customer_restriction(
        self,
        actor: AdminActor,
        user_id: uuid.UUID,
        restriction_id: uuid.UUID,
        payload: RestrictionLiftRequest,
    ) -> AccountRestrictionRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_customers")
        user = self._repo.get_customer_detail(user_id)
        if user is None or user.administrator is not None:
            raise NotFoundError("Customer account not found.")

        restriction = self._repo.get_restriction(restriction_id)
        if restriction is None or restriction.user_id != user.id:
            raise NotFoundError("Restriction record not found.")
        if not restriction.is_active:
            raise ConflictError("This restriction has already been lifted.")

        restriction.is_active = False
        restriction.ends_at = _utc_now()

        remaining_suspensions = any(
            r.id != restriction.id
            and r.is_active
            and r.restriction_type
            in {RestrictionType.SUSPENSION, RestrictionType.PERMANENT_BAN}
            for r in user.restrictions
        )
        sync_record = None
        if not remaining_suspensions and user.account_status == AccountStatus.SUSPENDED:
            is_verified = (
                user.customer_profile is not None
                and user.customer_profile.verification_status
                == VerificationStatus.APPROVED
            )
            user.account_status = (
                AccountStatus.ACTIVE if is_verified else AccountStatus.UNVERIFIED
            )
            if user.firebase_uid:
                sync_record = self._sync.enqueue_in_transaction(
                    sync_type=FirebaseSyncType.USER_DISABLED_STATE,
                    target_entity="user",
                    target_id=str(user.id),
                    user_id=user.id,
                    firebase_uid=user.firebase_uid,
                    idempotency_key=(
                        f"user_disabled_state:lift:{restriction.id}:enabled"
                    ),
                    desired_state="enabled",
                    requested_by_admin_id=actor.admin_id,
                )

        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_MANAGEMENT,
            severity=AuditSeverity.MEDIUM,
            description="Lifted customer account restriction.",
            target_entity="account_restriction",
            target_id=str(restriction.id),
            metadata={
                "userId": str(user.id),
                "reason": payload.reason.strip(),
                "newAccountStatus": user.account_status.value,
            },
        )
        self._session.commit()
        restriction_id_saved = restriction.id

        if sync_record is not None:
            self._sync.execute_sync_record(
                sync_record.id,
                actor=actor,
                is_retry=False,
                force=True,
            )

        refreshed = self._repo.get_restriction(restriction_id_saved)
        assert refreshed is not None
        return AccountRestrictionRead.model_validate(refreshed)

    def trigger_customer_recovery(
        self,
        actor: AdminActor,
        user_id: uuid.UUID,
    ) -> CustomerRecoveryResponse:
        self._auth.authorize_system_admin(actor, required_permission="customer_recovery")
        user = self._repo.get_customer_detail(user_id)
        if user is None or user.administrator is not None:
            raise NotFoundError("Customer account not found.")

        try:
            if self._password_reset_adapter is not None:
                self._password_reset_adapter.send_password_reset_email(user.email)
            else:
                self._identity.trigger_customer_password_reset(email=user.email)
        except IdentityProviderError as exc:
            self._audit.record_failure(
                actor=actor,
                action_type=AuditActionType.ACCOUNT_RECOVERY,
                severity=AuditSeverity.HIGH,
                failure_reason=str(exc),
                description="Customer password-reset delivery failed.",
                target_entity="user",
                target_id=str(user.id),
                metadata={"recoveryMethod": "email_dispatch"},
            )
            self._session.commit()
            raise ProviderError(str(exc)) from exc

        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_RECOVERY,
            severity=AuditSeverity.HIGH,
            description="Dispatched customer password-reset instructions via configured provider.",
            target_entity="user",
            target_id=str(user.id),
            metadata={"recoveryMethod": "email_dispatch"},
        )
        self._session.commit()
        return CustomerRecoveryResponse(
            user_id=user.id,
            email=user.email,
            reset_requested=True,
            message="If the account is eligible for recovery, password-reset instructions have been dispatched.",
        )

    # ------------------------------------------------------------------
    # B. Customer Verification Queue & Decision (Canonical Path)
    # ------------------------------------------------------------------

    def list_verifications(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: VerificationStatus | None = None,
    ) -> AdminVerificationQueuePageRead:
        self._auth.authorize_system_admin(
            actor,
            required_permission="review_verifications",
        )
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_verifications(
            page=page,
            page_size=page_size,
            status=status,
        )
        return AdminVerificationQueuePageRead(
            items=[
                AdminVerificationQueueItemRead(
                    verification_id=v.id,
                    user_id=v.user_id,
                    customer_name=v.user.full_name if v.user else "",
                    email=v.user.email if v.user else "",
                    verification_status=v.verification_status,
                    submitted_at=v.submitted_at,
                    reviewed_at=v.reviewed_at,
                )
                for v in rows
            ],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def get_verification_detail(
        self,
        actor: AdminActor,
        verification_id: uuid.UUID,
    ) -> AdminVerificationDetailRead:
        self._auth.authorize_system_admin(
            actor,
            required_permission="review_verifications",
        )
        ver = self._repo.get_verification_detail(verification_id)
        if ver is None:
            raise NotFoundError("Customer verification submission not found.")

        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.DATA_ACCESS,
            severity=AuditSeverity.MEDIUM,
            description="Authorized System Admin accessed customer KYC verification details.",
            target_entity="account_verification",
            target_id=str(ver.id),
            metadata={"targetUserId": str(ver.user_id)},
        )
        self._session.commit()

        user = ver.user
        return AdminVerificationDetailRead(
            verification_id=ver.id,
            user_id=ver.user_id,
            firebase_uid=user.firebase_uid if user else None,
            customer_name=user.full_name if user else "",
            email=user.email if user else "",
            username=user.username if user else "",
            verification_status=ver.verification_status,
            face_verification_reference=ver.face_verification_reference,
            face_verification_result=ver.face_verification_result,
            rejection_reason=ver.rejection_reason,
            submitted_at=ver.submitted_at,
            reviewed_at=ver.reviewed_at,
            contacts=[
                VerificationContactRead(
                    contact_kind=c.contact_kind,
                    phone_number=c.phone_number,
                    network_provider=c.network_provider,
                    is_verified=c.is_verified,
                )
                for c in ver.contacts
            ],
            addresses=[
                VerificationAddressRead(
                    address_type=a.address_type,
                    street_line=a.street_line,
                    barangay=a.barangay,
                    city=a.city,
                    province=a.province,
                    postal_code=a.postal_code,
                    country=a.country,
                )
                for a in ver.addresses
            ],
            identity_documents=[
                VerificationDocumentRead(
                    id=doc.id,
                    document_type=doc.document_type,
                    document_number_masked=doc.document_number_masked,
                    storage_reference=doc.storage_reference,
                    file_name=doc.file_name,
                    mime_type=doc.mime_type,
                    file_size_bytes=doc.file_size_bytes,
                )
                for doc in ver.identity_documents
            ],
            review_history=[
                VerificationReviewHistoryRead.model_validate(r)
                for r in sorted(ver.reviews, key=lambda item: item.reviewed_at, reverse=True)
            ],
        )

    def review_verification(
        self,
        actor: AdminActor,
        verification_id: uuid.UUID,
        payload: AdminVerificationDecisionRequest,
    ) -> AdminVerificationDetailRead:
        self._auth.authorize_system_admin(
            actor,
            required_permission="review_verifications",
        )
        ver = self._repo.get_verification_detail(verification_id)
        if ver is None or ver.user is None:
            raise NotFoundError("Customer verification submission not found.")
        if ver.user_id == actor.user_id:
            raise AuthorizationError(
                "Administrators cannot review their own verification submission."
            )
        if ver.verification_status in {
            VerificationStatus.APPROVED,
            VerificationStatus.REJECTED,
        }:
            raise ConflictError(
                f"Verification in terminal status '{ver.verification_status.value}' cannot be modified."
            )

        decision, new_status, _, requires_reason = _map_review_action(payload.action)
        reason = (payload.reason or "").strip()
        if requires_reason and not reason:
            raise ValidationError(
                "A reason is required when rejecting or requesting additional information."
            )

        prev_status = ver.verification_status
        now = _utc_now()
        ver.verification_status = new_status
        ver.reviewer_admin_id = actor.admin_id
        ver.reviewed_at = now
        ver.rejection_reason = reason or None

        user = ver.user
        profile = user.customer_profile
        if profile is None:
            profile = CustomerProfile(
                user_id=user.id,
                display_name=user.full_name,
                verification_status=new_status,
            )
            self._session.add(profile)
        else:
            profile.verification_status = new_status

        if new_status == VerificationStatus.APPROVED:
            user.account_status = AccountStatus.ACTIVE

        self._session.add(
            VerificationReview(
                verification_id=ver.id,
                reviewer_admin_id=actor.admin_id,
                decision=decision,
                reason=reason or None,
                reviewed_at=now,
            )
        )
        self._session.add(
            Notification(
                user_id=user.id,
                notification_type=NotificationType.VERIFICATION_UPDATE,
                title=f"Verification {new_status.value.replace('_', ' ').title()}",
                body=reason or f"Your account verification status is now {new_status.value}.",
                reference_entity="account_verification",
                reference_id=str(ver.id),
            )
        )
        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.ACCOUNT_VERIFICATION,
            severity=AuditSeverity.HIGH,
            description=f"Customer verification decision: {payload.action}.",
            target_entity="account_verification",
            target_id=str(ver.id),
            metadata={
                "userId": str(user.id),
                "previousStatus": prev_status.value,
                "newStatus": new_status.value,
            },
        )
        sync_record = None
        if user.firebase_uid:
            sync_record = self._sync.enqueue_in_transaction(
                sync_type=FirebaseSyncType.VERIFICATION_DECISION,
                target_entity="account_verification",
                target_id=str(ver.id),
                user_id=user.id,
                firebase_uid=user.firebase_uid,
                idempotency_key=f"verification_decision:{ver.id}:{new_status.value}",
                desired_state=new_status.value,
                requested_by_admin_id=actor.admin_id,
            )

        self._session.commit()
        ver_id_saved = ver.id

        if sync_record is not None:
            self._sync.execute_sync_record(
                sync_record.id,
                actor=actor,
                is_retry=False,
                force=True,
            )

        return self.get_verification_detail(actor, ver_id_saved)

    # ------------------------------------------------------------------
    # C. Vendor Application Queue & Provisioning (Canonical Path)
    # ------------------------------------------------------------------

    def list_vendor_applications(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: VendorApplicationStatus | None = None,
    ) -> AdminVendorApplicationQueuePageRead:
        self._auth.authorize_system_admin(
            actor,
            required_permission="review_vendor_applications",
        )
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_vendor_applications(
            page=page,
            page_size=page_size,
            status=status,
        )
        return AdminVendorApplicationQueuePageRead(
            items=[
                AdminVendorApplicationQueueItemRead(
                    application_id=app.id,
                    user_id=app.user_id,
                    applicant_name=app.user.full_name if app.user else "",
                    business_name=(
                        app.business_details.legal_business_name
                        if app.business_details
                        else "Unnamed Business"
                    ),
                    service_categories=list(app.service_categories or []),
                    application_status=app.application_status,
                    submitted_at=app.submitted_at,
                    reviewed_at=app.reviewed_at,
                )
                for app in rows
            ],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def get_vendor_application_detail(
        self,
        actor: AdminActor,
        application_id: uuid.UUID,
    ) -> AdminVendorApplicationDetailRead:
        self._auth.authorize_system_admin(
            actor,
            required_permission="review_vendor_applications",
        )
        app = self._repo.get_vendor_application_detail(application_id)
        if app is None:
            raise NotFoundError("Vendor application not found.")

        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.DATA_ACCESS,
            severity=AuditSeverity.MEDIUM,
            description="Authorized System Admin accessed vendor application details.",
            target_entity="vendor_application",
            target_id=str(app.id),
            metadata={"applicantUserId": str(app.user_id)},
        )
        self._session.commit()

        user = app.user
        bd = app.business_details
        payout = app.payout_onboarding
        return AdminVendorApplicationDetailRead(
            application_id=app.id,
            user_id=app.user_id,
            firebase_uid=user.firebase_uid if user else None,
            applicant_name=user.full_name if user else "",
            applicant_email=user.email if user else "",
            applicant_verification_status=(
                user.customer_profile.verification_status
                if user and user.customer_profile
                else VerificationStatus.UNVERIFIED
            ),
            application_status=app.application_status,
            service_categories=list(app.service_categories or []),
            service_specialties=list(app.service_specialties or []),
            service_descriptions=app.service_descriptions,
            portfolio_references=list(app.portfolio_references or []),
            tax_identification_masked=app.tax_identification_masked,
            tax_acknowledged=app.tax_acknowledged,
            terms_accepted=app.terms_accepted,
            rejection_reason=app.rejection_reason,
            submitted_at=app.submitted_at,
            reviewed_at=app.reviewed_at,
            business_details=(
                VendorBusinessDetailsRead(
                    legal_business_name=bd.legal_business_name,
                    business_entity_type=bd.business_entity_type,
                    business_address=bd.business_address,
                    operating_address=bd.operating_address,
                    service_coverage=bd.service_coverage,
                    years_in_operation=bd.years_in_operation,
                    number_of_staff=bd.number_of_staff,
                )
                if bd
                else None
            ),
            contacts=[
                VendorContactRead(
                    contact_kind=c.contact_kind,
                    full_name=c.full_name,
                    role_title=c.role_title,
                    main_phone=c.main_phone,
                    backup_phone=c.backup_phone,
                    email=c.email,
                )
                for c in app.contacts
            ],
            permits=[
                VendorPermitRead(
                    id=p.id,
                    permit_type=p.permit_type,
                    permit_number_masked=p.permit_number_masked,
                    storage_reference=p.storage_reference,
                    file_name=p.file_name,
                    file_size_bytes=p.file_size_bytes,
                )
                for p in app.permits
            ],
            payout_onboarding=(
                VendorPayoutSummaryRead(
                    payout_method=payout.payout_method,
                    account_holder=payout.account_holder,
                    masked_account_number=payout.masked_account_number,
                    verification_status=payout.verification_status,
                )
                if payout
                else None
            ),
            review_history=[
                VendorReviewHistoryRead.model_validate(r)
                for r in sorted(app.reviews, key=lambda item: item.reviewed_at, reverse=True)
            ],
        )

    def review_vendor_application(
        self,
        actor: AdminActor,
        application_id: uuid.UUID,
        payload: AdminVendorApplicationDecisionRequest,
    ) -> AdminVendorApplicationDetailRead:
        self._auth.authorize_system_admin(
            actor,
            required_permission="review_vendor_applications",
        )
        app = self._repo.get_vendor_application_detail(application_id)
        if app is None or app.user is None:
            raise NotFoundError("Vendor application not found.")
        if app.user_id == actor.user_id:
            raise AuthorizationError(
                "Administrators cannot review their own vendor application."
            )
        if app.application_status in {
            VendorApplicationStatus.APPROVED,
            VendorApplicationStatus.REJECTED,
        }:
            raise ConflictError(
                f"Vendor application in terminal status '{app.application_status.value}' cannot be modified."
            )

        decision, _, new_status, requires_reason = _map_review_action(payload.action)
        reason = (payload.reason or "").strip()
        if requires_reason and not reason:
            raise ValidationError(
                "A reason is required when rejecting or requesting additional information."
            )

        user = app.user
        is_verified = (
            user.customer_profile is not None
            and user.customer_profile.verification_status == VerificationStatus.APPROVED
        )
        if new_status == VendorApplicationStatus.APPROVED and not is_verified:
            raise ConflictError(
                "Cannot approve vendor application because customer verification is not approved."
            )

        prev_status = app.application_status
        now = _utc_now()
        app.application_status = new_status
        app.reviewer_admin_id = actor.admin_id
        app.reviewed_at = now
        app.rejection_reason = reason or None

        if new_status == VendorApplicationStatus.APPROVED:
            bd = app.business_details
            vendor = user.vendor_profile
            if vendor is None:
                vendor = VendorProfile(
                    user_id=user.id,
                    approved_application_id=app.id,
                    business_name=(
                        bd.legal_business_name if bd else f"{user.full_name} Services"
                    ),
                    business_entity_type=(
                        bd.business_entity_type if bd else "Sole Proprietorship"
                    ),
                    operating_address=bd.operating_address if bd else "Philippines",
                    service_coverage=bd.service_coverage if bd else "Metro Manila",
                    is_active=True,
                )
                self._session.add(vendor)
                self._session.flush()
            else:
                vendor.approved_application_id = app.id
                vendor.is_active = True
                if bd is not None:
                    vendor.business_name = bd.legal_business_name
                    vendor.business_entity_type = bd.business_entity_type
                    vendor.operating_address = bd.operating_address
                    vendor.service_coverage = bd.service_coverage

            if app.payout_onboarding is not None:
                app.payout_onboarding.vendor_profile_id = vendor.id
                app.payout_onboarding.verification_status = VerificationStatus.APPROVED

        self._session.add(
            VendorReview(
                application_id=app.id,
                reviewer_admin_id=actor.admin_id,
                decision=decision,
                reason=reason or None,
                reviewed_at=now,
            )
        )
        self._session.add(
            Notification(
                user_id=user.id,
                notification_type=NotificationType.VENDOR_UPDATE,
                title=f"Vendor Application {new_status.value.replace('_', ' ').title()}",
                body=reason or f"Your vendor application status is now {new_status.value}.",
                reference_entity="vendor_application",
                reference_id=str(app.id),
            )
        )
        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.VENDOR_MANAGEMENT,
            severity=AuditSeverity.HIGH,
            description=f"Vendor application decision: {payload.action}.",
            target_entity="vendor_application",
            target_id=str(app.id),
            metadata={
                "userId": str(user.id),
                "previousStatus": prev_status.value,
                "newStatus": new_status.value,
            },
        )
        sync_record = None
        if user.firebase_uid:
            sync_record = self._sync.enqueue_in_transaction(
                sync_type=FirebaseSyncType.VENDOR_APPLICATION_DECISION,
                target_entity="vendor_application",
                target_id=str(app.id),
                user_id=user.id,
                firebase_uid=user.firebase_uid,
                idempotency_key=(
                    f"vendor_application_decision:{app.id}:{new_status.value}"
                ),
                desired_state=new_status.value,
                requested_by_admin_id=actor.admin_id,
            )

        self._session.commit()
        app_id_saved = app.id

        if sync_record is not None:
            self._sync.execute_sync_record(
                sync_record.id,
                actor=actor,
                is_retry=False,
                force=True,
            )

        return self.get_vendor_application_detail(actor, app_id_saved)

    # ------------------------------------------------------------------
    # D. Service Listing Moderation
    # ------------------------------------------------------------------

    def list_services(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: ServiceStatus | None = None,
        search: str | None = None,
    ) -> AdminServiceQueuePageRead:
        self._auth.authorize_system_admin(actor, required_permission="moderate_services")
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_services_for_moderation(
            page=page,
            page_size=page_size,
            status=status,
            search=search,
        )
        return AdminServiceQueuePageRead(
            items=[
                AdminServiceQueueItemRead(
                    service_id=s.id,
                    vendor_id=s.vendor_id,
                    vendor_business_name=s.vendor.business_name if s.vendor else "",
                    category_name=s.category.name if s.category else "",
                    name=s.name,
                    specialty=s.specialty,
                    starting_price=s.starting_price,
                    pricing_method=s.pricing_method,
                    status=s.status,
                    moderation_notes=s.moderation_notes,
                    reviewed_at=s.reviewed_at,
                    created_at=s.created_at,
                )
                for s in rows
            ],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def get_service_detail(
        self,
        actor: AdminActor,
        service_id: uuid.UUID,
    ) -> AdminServiceDetailRead:
        self._auth.authorize_system_admin(actor, required_permission="moderate_services")
        s = self._repo.get_service_for_moderation(service_id)
        if s is None:
            raise NotFoundError("Service listing not found.")
        return AdminServiceDetailRead(
            service_id=s.id,
            vendor_id=s.vendor_id,
            vendor_business_name=s.vendor.business_name if s.vendor else "",
            category_name=s.category.name if s.category else "",
            name=s.name,
            description=s.description,
            specialty=s.specialty,
            starting_price=s.starting_price,
            pricing_method=s.pricing_method,
            status=s.status,
            service_coverage=s.service_coverage,
            additional_requirements=s.additional_requirements,
            moderation_notes=s.moderation_notes,
            reviewed_by_admin_id=s.reviewed_by_admin_id,
            reviewed_at=s.reviewed_at,
            packages=[
                {
                    "id": str(pkg.id),
                    "package_name": pkg.package_name,
                    "price": str(pkg.price),
                    "description": pkg.description,
                }
                for pkg in s.packages
            ],
            images=[
                {
                    "id": str(img.id),
                    "storage_reference": img.storage_reference,
                    "caption": img.caption,
                    "is_primary": img.is_primary,
                }
                for img in s.images
            ],
            moderation_history=[
                ServiceModerationHistoryRead.model_validate(h)
                for h in sorted(
                    s.moderation_reviews, key=lambda x: x.reviewed_at, reverse=True
                )
            ],
        )

    def moderate_service(
        self,
        actor: AdminActor,
        service_id: uuid.UUID,
        payload: AdminServiceModerationRequest,
    ) -> AdminServiceDetailRead:
        self._auth.authorize_system_admin(actor, required_permission="moderate_services")
        service = self._repo.get_service_for_moderation(service_id)
        if service is None:
            raise NotFoundError("Service listing not found.")
        if service.vendor is not None and service.vendor.user_id == actor.user_id:
            raise AuthorizationError("Administrators cannot moderate their own services.")

        decision_map = {
            "approve": (ServiceStatus.ACTIVE, False),
            "request_revision": (ServiceStatus.REQUIRES_REVISION, True),
            "reject": (ServiceStatus.REJECTED, True),
            "suspend": (ServiceStatus.SUSPENDED, True),
        }
        new_status, requires_reason = decision_map[payload.decision]
        reason = (payload.reason or "").strip()
        if requires_reason and not reason:
            raise ValidationError(
                "An explanation is required for rejection, revision requests, or suspension."
            )

        prev_status = service.status
        now = _utc_now()
        service.status = new_status
        service.moderation_notes = reason or None
        service.reviewed_by_admin_id = actor.admin_id
        service.reviewed_at = now

        self._session.add(
            ServiceModerationReview(
                service_id=service.id,
                reviewer_admin_id=actor.admin_id,
                previous_status=prev_status,
                new_status=new_status,
                reason=reason or None,
                reviewed_at=now,
            )
        )
        if service.vendor is not None:
            self._session.add(
                Notification(
                    user_id=service.vendor.user_id,
                    notification_type=NotificationType.VENDOR_UPDATE,
                    title=f"Service Listing {new_status.value.replace('_', ' ').title()}",
                    body=(
                        f"{service.name}: {reason}"
                        if reason
                        else f"Your service listing '{service.name}' is now {new_status.value}."
                    ),
                    reference_entity="service",
                    reference_id=str(service.id),
                )
            )
        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.SERVICE_MANAGEMENT,
            severity=(
                AuditSeverity.HIGH
                if new_status in {ServiceStatus.REJECTED, ServiceStatus.SUSPENDED}
                else AuditSeverity.MEDIUM
            ),
            description=f"Service moderation decision ({payload.decision}) on '{service.name}'.",
            target_entity="service",
            target_id=str(service.id),
            metadata={
                "previousStatus": prev_status.value,
                "newStatus": new_status.value,
                "reason": reason or None,
            },
        )
        self._session.commit()
        return self.get_service_detail(actor, service.id)

    # ------------------------------------------------------------------
    # E. Support Tickets, Complaints & Review Moderation
    # ------------------------------------------------------------------

    def list_support_tickets(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: TicketStatus | None = None,
    ) -> AdminSupportTicketPageRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_support")
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_support_tickets(
            page=page,
            page_size=page_size,
            status=status,
        )
        return AdminSupportTicketPageRead(
            items=[
                AdminSupportTicketRead(
                    id=t.id,
                    ticket_reference=t.ticket_reference,
                    user_id=t.user_id,
                    user_name=t.user.full_name if t.user else "",
                    user_email=t.user.email if t.user else "",
                    assigned_admin_id=t.assigned_admin_id,
                    subject=t.subject,
                    description=t.description,
                    priority=t.priority,
                    status=t.status,
                    resolution_notes=t.resolution_notes,
                    resolved_at=t.resolved_at,
                    created_at=t.created_at,
                )
                for t in rows
            ],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def update_support_ticket(
        self,
        actor: AdminActor,
        ticket_id: uuid.UUID,
        payload: AdminSupportTicketUpdateRequest,
    ) -> AdminSupportTicketRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_support")
        ticket = self._repo.get_support_ticket(ticket_id)
        if ticket is None:
            raise NotFoundError("Support ticket not found.")

        prev_status = ticket.status
        if payload.assign_to_me:
            ticket.assigned_admin_id = actor.admin_id
        if payload.status is not None:
            ticket.status = payload.status
            if payload.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
                ticket.resolved_at = _utc_now()
        if payload.resolution_notes is not None:
            ticket.resolution_notes = payload.resolution_notes.strip() or None

        self._session.add(
            Notification(
                user_id=ticket.user_id,
                notification_type=NotificationType.ADMIN_NOTICE,
                title=f"Support Ticket {ticket.ticket_reference} Updated",
                body=ticket.resolution_notes
                or f"Your support ticket status is now {ticket.status.value}.",
                reference_entity="support_ticket",
                reference_id=str(ticket.id),
            )
        )
        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.ADMINISTRATIVE_ACTION,
            severity=AuditSeverity.LOW,
            description=f"Updated support ticket {ticket.ticket_reference}.",
            target_entity="support_ticket",
            target_id=str(ticket.id),
            metadata={
                "previousStatus": prev_status.value,
                "newStatus": ticket.status.value,
            },
        )
        self._session.commit()
        refreshed = self._repo.get_support_ticket(ticket.id)
        assert refreshed is not None
        return AdminSupportTicketRead(
            id=refreshed.id,
            ticket_reference=refreshed.ticket_reference,
            user_id=refreshed.user_id,
            user_name=refreshed.user.full_name if refreshed.user else "",
            user_email=refreshed.user.email if refreshed.user else "",
            assigned_admin_id=refreshed.assigned_admin_id,
            subject=refreshed.subject,
            description=refreshed.description,
            priority=refreshed.priority,
            status=refreshed.status,
            resolution_notes=refreshed.resolution_notes,
            resolved_at=refreshed.resolved_at,
            created_at=refreshed.created_at,
        )

    def list_complaints(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        status: ComplaintStatus | None = None,
    ) -> AdminComplaintPageRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_support")
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_complaints(
            page=page,
            page_size=page_size,
            status=status,
        )
        return AdminComplaintPageRead(
            items=[self._serialize_complaint(c) for c in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def update_complaint(
        self,
        actor: AdminActor,
        complaint_id: uuid.UUID,
        payload: AdminComplaintUpdateRequest,
    ) -> AdminComplaintRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_support")
        complaint = self._repo.get_complaint(complaint_id)
        if complaint is None:
            raise NotFoundError("Complaint record not found.")

        prev_status = complaint.status
        if payload.assign_to_me:
            complaint.assigned_admin_id = actor.admin_id
        if payload.status is not None:
            complaint.status = payload.status
            if payload.status in {ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED}:
                complaint.resolved_at = _utc_now()
        if payload.resolution_notes is not None:
            complaint.resolution_notes = payload.resolution_notes.strip() or None
        if payload.escalated_for_refund is not None:
            complaint.escalated_for_refund = payload.escalated_for_refund

        # Decision 3: System Admins investigate and optionally escalate financial disputes,
        # never issuing Xendit refunds or modifying settlement records directly.
        self._session.add(
            Notification(
                user_id=complaint.complainant_id,
                notification_type=NotificationType.ADMIN_NOTICE,
                title=f"Complaint {complaint.status.value.replace('_', ' ').title()}",
                body=complaint.resolution_notes
                or f"Your complaint '{complaint.subject}' was updated to {complaint.status.value}.",
                reference_entity="complaint",
                reference_id=str(complaint.id),
            )
        )
        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.ADMINISTRATIVE_ACTION,
            severity=AuditSeverity.MEDIUM,
            description=f"Updated complaint investigation status to {complaint.status.value}.",
            target_entity="complaint",
            target_id=str(complaint.id),
            metadata={
                "previousStatus": prev_status.value,
                "newStatus": complaint.status.value,
                "escalatedForRefund": complaint.escalated_for_refund,
            },
        )
        self._session.commit()
        refreshed = self._repo.get_complaint(complaint.id)
        assert refreshed is not None
        return self._serialize_complaint(refreshed)

    def list_reviews(
        self,
        actor: AdminActor,
        *,
        page: int = 1,
        page_size: int = 20,
        is_published: bool | None = None,
    ) -> AdminReviewPageRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_support")
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        rows, total = self._repo.list_reviews(
            page=page,
            page_size=page_size,
            is_published=is_published,
        )
        return AdminReviewPageRead(
            items=[self._serialize_review(r) for r in rows],
            page=page,
            page_size=page_size,
            total=total,
            has_more=page * page_size < total,
        )

    def moderate_review(
        self,
        actor: AdminActor,
        review_id: uuid.UUID,
        payload: AdminReviewModerationRequest,
    ) -> AdminReviewRead:
        self._auth.authorize_system_admin(actor, required_permission="manage_support")
        review = self._repo.get_review(review_id)
        if review is None:
            raise NotFoundError("Customer review not found.")
        if review.customer_id == actor.user_id:
            raise AuthorizationError("Administrators cannot moderate their own review.")

        review.is_published = payload.is_published
        review.moderated_by_admin_id = actor.admin_id
        review.moderation_reason = payload.reason.strip()
        review.moderated_at = _utc_now()
        self._session.flush()
        RatingAggregationService(self._session).recalculate_vendor_rating(
            review.vendor_id
        )

        self._audit.record_success(
            actor=actor,
            action_type=AuditActionType.REVIEW_MANAGEMENT,
            severity=AuditSeverity.MEDIUM,
            description=f"Review visibility set to is_published={payload.is_published}.",
            target_entity="review",
            target_id=str(review.id),
            metadata={"reason": review.moderation_reason},
        )
        self._session.commit()
        refreshed = self._repo.get_review(review.id)
        assert refreshed is not None
        return self._serialize_review(refreshed)

    @staticmethod
    def _serialize_complaint(c) -> AdminComplaintRead:
        return AdminComplaintRead(
            id=c.id,
            booking_id=c.booking_id,
            booking_reference=c.booking.booking_reference if c.booking else None,
            complainant_id=c.complainant_id,
            complainant_name=c.complainant.full_name if c.complainant else "",
            against_user_id=c.against_user_id,
            against_user_name=c.against_user.full_name if c.against_user else None,
            assigned_admin_id=c.assigned_admin_id,
            subject=c.subject,
            description=c.description,
            status=c.status,
            resolution_notes=c.resolution_notes,
            escalated_for_refund=c.escalated_for_refund,
            resolved_at=c.resolved_at,
            created_at=c.created_at,
        )

    @staticmethod
    def _serialize_review(r) -> AdminReviewRead:
        return AdminReviewRead(
            id=r.id,
            booking_id=r.booking_id,
            booking_reference=r.booking.booking_reference if r.booking else "",
            customer_id=r.customer_id,
            customer_name=r.customer.full_name if r.customer else "",
            vendor_id=r.vendor_id,
            vendor_business_name=r.vendor.business_name if r.vendor else "",
            rating_score=r.rating_score,
            title=r.title,
            comment=r.comment,
            is_published=r.is_published,
            moderated_by_admin_id=r.moderated_by_admin_id,
            moderation_reason=r.moderation_reason,
            moderated_at=r.moderated_at,
            created_at=r.created_at,
        )
