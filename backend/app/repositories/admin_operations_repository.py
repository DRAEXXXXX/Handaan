from __future__ import annotations

import uuid

from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.administration import AccountRestriction
from app.models.base import (
    AccountStatus,
    ComplaintStatus,
    ServiceStatus,
    TicketStatus,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.models.communications import Complaint, Review, SupportTicket
from app.models.identity import Administrator, User
from app.models.marketplace import Service
from app.models.vendors import VendorApplication
from app.models.verification import AccountVerification
from app.repositories.base import BaseRepository


class AdminOperationsRepository(BaseRepository[User]):
    """Queries for System Admin customer, verification, vendor, service, and support operations."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, User)

    def list_customers(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        verification_status: VerificationStatus | None = None,
        account_status: AccountStatus | None = None,
    ) -> tuple[list[User], int]:
        admin_user_ids = select(Administrator.user_id)
        filters = [User.deleted_at.is_(None), ~User.id.in_(admin_user_ids)]
        if account_status is not None:
            filters.append(User.account_status == account_status)
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(User.first_name).like(term),
                    func.lower(User.last_name).like(term),
                    func.lower(User.email).like(term),
                    func.lower(User.username).like(term),
                )
            )

        base = select(User).where(*filters)
        if verification_status is not None:
            base = base.join(User.customer_profile).where(
                User.customer_profile.has(verification_status=verification_status)
            )

        total = int(
            self._session.scalar(select(func.count()).select_from(base.subquery())) or 0
        )
        stmt = (
            base.options(
                selectinload(User.customer_profile),
                selectinload(User.vendor_profile),
                selectinload(User.restrictions),
                selectinload(User.customer_bookings),
            )
            .order_by(desc(User.created_at))
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def get_customer_detail(self, user_id: uuid.UUID) -> User | None:
        stmt = (
            select(User)
            .options(
                selectinload(User.administrator),
                selectinload(User.customer_profile),
                selectinload(User.vendor_profile),
                selectinload(User.restrictions),
                selectinload(User.customer_bookings),
                selectinload(User.inquiries),
                selectinload(User.verifications).selectinload(
                    AccountVerification.reviews
                ),
            )
            .where(User.id == user_id, User.deleted_at.is_(None))
        )
        return self._session.scalar(stmt)

    def get_restriction(self, restriction_id: uuid.UUID) -> AccountRestriction | None:
        return self._session.get(AccountRestriction, restriction_id)

    def list_verifications(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: VerificationStatus | None = None,
    ) -> tuple[list[AccountVerification], int]:
        filters = []
        if status is not None:
            filters.append(AccountVerification.verification_status == status)
        total = int(
            self._session.scalar(
                select(func.count(AccountVerification.id)).where(*filters)
            )
            or 0
        )
        stmt = (
            select(AccountVerification)
            .options(joinedload(AccountVerification.user))
            .where(*filters)
            .order_by(
                desc(AccountVerification.submitted_at),
                desc(AccountVerification.created_at),
            )
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def get_verification_detail(
        self,
        verification_id: uuid.UUID,
    ) -> AccountVerification | None:
        stmt = (
            select(AccountVerification)
            .options(
                joinedload(AccountVerification.user).selectinload(User.customer_profile),
                selectinload(AccountVerification.contacts),
                selectinload(AccountVerification.addresses),
                selectinload(AccountVerification.identity_documents),
                selectinload(AccountVerification.reviews),
            )
            .where(AccountVerification.id == verification_id)
        )
        return self._session.scalar(stmt)

    def list_vendor_applications(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: VendorApplicationStatus | None = None,
    ) -> tuple[list[VendorApplication], int]:
        filters = []
        if status is not None:
            filters.append(VendorApplication.application_status == status)
        total = int(
            self._session.scalar(
                select(func.count(VendorApplication.id)).where(*filters)
            )
            or 0
        )
        stmt = (
            select(VendorApplication)
            .options(
                joinedload(VendorApplication.user),
                joinedload(VendorApplication.business_details),
            )
            .where(*filters)
            .order_by(
                desc(VendorApplication.submitted_at),
                desc(VendorApplication.created_at),
            )
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def get_vendor_application_detail(
        self,
        application_id: uuid.UUID,
    ) -> VendorApplication | None:
        stmt = (
            select(VendorApplication)
            .options(
                joinedload(VendorApplication.user).selectinload(User.customer_profile),
                joinedload(VendorApplication.user).selectinload(User.vendor_profile),
                joinedload(VendorApplication.business_details),
                selectinload(VendorApplication.contacts),
                selectinload(VendorApplication.permits),
                joinedload(VendorApplication.payout_onboarding),
                selectinload(VendorApplication.reviews),
            )
            .where(VendorApplication.id == application_id)
        )
        return self._session.scalar(stmt)

    def list_services_for_moderation(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: ServiceStatus | None = None,
        search: str | None = None,
    ) -> tuple[list[Service], int]:
        filters = [Service.deleted_at.is_(None)]
        if status is not None:
            filters.append(Service.status == status)
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(Service.name).like(term),
                    func.lower(Service.specialty).like(term),
                )
            )
        total = int(
            self._session.scalar(select(func.count(Service.id)).where(*filters)) or 0
        )
        stmt = (
            select(Service)
            .options(
                joinedload(Service.vendor),
                joinedload(Service.category),
            )
            .where(*filters)
            .order_by(desc(Service.created_at))
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def get_service_for_moderation(self, service_id: uuid.UUID) -> Service | None:
        stmt = (
            select(Service)
            .options(
                joinedload(Service.vendor),
                joinedload(Service.category),
                selectinload(Service.packages),
                selectinload(Service.images),
                selectinload(Service.moderation_reviews),
            )
            .where(Service.id == service_id, Service.deleted_at.is_(None))
        )
        return self._session.scalar(stmt)

    def list_support_tickets(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: TicketStatus | None = None,
    ) -> tuple[list[SupportTicket], int]:
        filters = []
        if status is not None:
            filters.append(SupportTicket.status == status)
        total = int(
            self._session.scalar(select(func.count(SupportTicket.id)).where(*filters))
            or 0
        )
        stmt = (
            select(SupportTicket)
            .options(joinedload(SupportTicket.user))
            .where(*filters)
            .order_by(desc(SupportTicket.created_at))
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def get_support_ticket(self, ticket_id: uuid.UUID) -> SupportTicket | None:
        stmt = (
            select(SupportTicket)
            .options(joinedload(SupportTicket.user))
            .where(SupportTicket.id == ticket_id)
        )
        return self._session.scalar(stmt)

    def list_complaints(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: ComplaintStatus | None = None,
    ) -> tuple[list[Complaint], int]:
        filters = []
        if status is not None:
            filters.append(Complaint.status == status)
        total = int(
            self._session.scalar(select(func.count(Complaint.id)).where(*filters)) or 0
        )
        stmt = (
            select(Complaint)
            .options(
                joinedload(Complaint.booking),
                joinedload(Complaint.complainant),
                joinedload(Complaint.against_user),
            )
            .where(*filters)
            .order_by(desc(Complaint.created_at))
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def get_complaint(self, complaint_id: uuid.UUID) -> Complaint | None:
        stmt = (
            select(Complaint)
            .options(
                joinedload(Complaint.booking),
                joinedload(Complaint.complainant),
                joinedload(Complaint.against_user),
            )
            .where(Complaint.id == complaint_id)
        )
        return self._session.scalar(stmt)

    def list_reviews(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        is_published: bool | None = None,
    ) -> tuple[list[Review], int]:
        filters = []
        if is_published is not None:
            filters.append(Review.is_published == is_published)
        total = int(
            self._session.scalar(select(func.count(Review.id)).where(*filters)) or 0
        )
        stmt = (
            select(Review)
            .options(
                joinedload(Review.booking),
                joinedload(Review.customer),
                joinedload(Review.vendor),
            )
            .where(*filters)
            .order_by(desc(Review.created_at))
            .offset(max(page - 1, 0) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(stmt).unique().all()), total

    def get_review(self, review_id: uuid.UUID) -> Review | None:
        stmt = (
            select(Review)
            .options(
                joinedload(Review.booking),
                joinedload(Review.customer),
                joinedload(Review.vendor),
            )
            .where(Review.id == review_id)
        )
        return self._session.scalar(stmt)
