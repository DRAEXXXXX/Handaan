from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.base import (
    AccountStatus,
    ContactKind,
    DocumentType,
    ReviewDecision,
    VendorApplicationStatus,
    VerificationStatus,
)
from app.models.identity import Administrator, CustomerProfile, User
from app.models.vendors import (
    BusinessContact,
    BusinessDetails,
    BusinessPermit,
    VendorApplication,
    VendorPayout,
    VendorProfile,
    VendorReview,
)
from app.models.verification import AccountVerification, IdentityDocument
from app.scripts.seeders.seeder_utils import (
    SeederStats,
    ensure_safe_seed_environment,
    get_or_create_by_id,
    get_or_create_by_unique,
    is_firebase_sync_enabled,
    make_user_sync_updater,
    resolve_dev_firebase_uid,
    stable_seed_uuid,
)
from app.services.firebase_identity_service import FirebaseIdentityService


def _seed_verified_customer_base(
    session: Session,
    stats: SeederStats,
    *,
    key: str,
    email: str,
    username: str,
    first_name: str,
    last_name: str,
    now: datetime,
    reviewer_id,
) -> User:
    fb_uid = resolve_dev_firebase_uid(
        email=email,
        display_name=f"{first_name} {last_name}",
        seed_key=f"user:{key}",
    )
    user = get_or_create_by_unique(
        session,
        User,
        User.email == email,
        stable_seed_uuid(f"user:{key}"),
        lambda: User(
            firebase_uid=fb_uid,
            email=email,
            username=username,
            first_name=first_name,
            last_name=last_name,
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
            is_seed_data=True,
        ),
        stats,
        updater=make_user_sync_updater(
            firebase_uid=fb_uid,
            username=username,
            first_name=first_name,
            last_name=last_name,
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
        ),
    )
    get_or_create_by_unique(
        session,
        CustomerProfile,
        CustomerProfile.user_id == user.id,
        stable_seed_uuid(f"cust_profile:{key}"),
        lambda: CustomerProfile(
            user_id=user.id,
            display_name=f"{first_name} {last_name}",
            verification_status=VerificationStatus.APPROVED,
            marketing_opt_in=True,
            is_seed_data=True,
        ),
        stats,
    )
    kyc = get_or_create_by_id(
        session,
        AccountVerification,
        stable_seed_uuid(f"kyc:{key}"),
        lambda: AccountVerification(
            user_id=user.id,
            verification_status=VerificationStatus.APPROVED,
            face_verification_reference=f"https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/{key}_face.jpg",
            face_verification_result="matched",
            submitted_at=now,
            reviewed_at=now,
            reviewer_admin_id=reviewer_id,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        IdentityDocument,
        stable_seed_uuid(f"kyc_doc:{key}"),
        lambda: IdentityDocument(
            verification_id=kyc.id,
            document_type=DocumentType.GOVERNMENT_ID,
            document_number_masked="****-****-4410",
            storage_reference=f"https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/{key}_id.jpg",
            file_name=f"{key}_gov_id.jpg",
            mime_type="image/jpeg",
            file_size_bytes=210000,
            is_seed_data=True,
        ),
        stats,
    )
    return user


def seed_vendors(session: Session) -> SeederStats:
    stats = SeederStats("seed_vendors")
    now = datetime.now(timezone.utc)
    sys_admin = session.scalar(select(Administrator).limit(1))
    reviewer_id = sys_admin.id if sys_admin else None

    # 5. Vendor Applicant: applicant@handaan.local (Approved Customer, Under Review Vendor App)
    applicant_user = _seed_verified_customer_base(
        session,
        stats,
        key="applicant",
        email="applicant@handaan.local",
        username="vendor_applicant",
        first_name="Marco",
        last_name="Villanueva",
        now=now,
        reviewer_id=reviewer_id,
    )
    applicant_app = get_or_create_by_id(
        session,
        VendorApplication,
        stable_seed_uuid("vendor_app:applicant"),
        lambda: VendorApplication(
            user_id=applicant_user.id,
            application_status=VendorApplicationStatus.UNDER_REVIEW,
            service_categories=["Photo & Video", "Production"],
            service_specialties=["Weddings", "Corporate Events"],
            service_descriptions="Editorial event photography and highlight films.",
            portfolio_references=[
                {
                    "fileName": "litrato_portfolio.pdf",
                    "storagePath": "https://res.cloudinary.com/dfqsud2z/raw/upload/v1/handaan/seed/litrato_portfolio.pdf",
                }
            ],
            tax_identification_masked="***-***-789-000",
            tax_acknowledged=True,
            terms_accepted=True,
            submitted_at=now,
            reviewer_admin_id=reviewer_id,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_unique(
        session,
        BusinessDetails,
        BusinessDetails.application_id == applicant_app.id,
        stable_seed_uuid("biz_details:applicant"),
        lambda: BusinessDetails(
            application_id=applicant_app.id,
            legal_business_name="Litrato & Film Collective",
            business_entity_type="Sole Proprietorship",
            business_address="18 Katipunan Ave., Quezon City",
            operating_address="Metro Manila & Rizal",
            service_coverage="Metro Manila, Rizal, Cavite",
            years_in_operation=4,
            number_of_staff=8,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        BusinessContact,
        stable_seed_uuid("biz_contact:applicant:primary"),
        lambda: BusinessContact(
            application_id=applicant_app.id,
            contact_kind=ContactKind.PRIMARY,
            full_name="Marco Villanueva",
            role_title="Founder & Lead Shooter",
            main_phone="+639172000001",
            backup_phone="+639182000002",
            email="applicant@handaan.local",
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        BusinessContact,
        stable_seed_uuid("biz_contact:applicant:onsite"),
        lambda: BusinessContact(
            application_id=applicant_app.id,
            contact_kind=ContactKind.ONSITE_COORDINATOR,
            full_name="Bea Soriano",
            role_title="Production Coordinator",
            main_phone="+639172000003",
            backup_phone="+639192000004",
            email="production@litrato.local",
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        BusinessPermit,
        stable_seed_uuid("biz_permit:applicant"),
        lambda: BusinessPermit(
            application_id=applicant_app.id,
            permit_type="Mayor's Business Permit",
            permit_number_masked="QC-2026-****41",
            storage_reference="https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/applicant_permit.jpg",
            file_name="qc_permit_2026.jpg",
            file_size_bytes=312000,
            expires_on=date(2027, 12, 31),
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_unique(
        session,
        VendorPayout,
        VendorPayout.application_id == applicant_app.id,
        stable_seed_uuid("vendor_payout:applicant"),
        lambda: VendorPayout(
            application_id=applicant_app.id,
            payout_method="Bank Transfer (BPI)",
            account_holder="Marco Villanueva",
            secure_payout_reference="xendit_payout_ref_applicant_01",
            masked_account_number="****5612",
            verification_status=VerificationStatus.UNDER_REVIEW,
            is_seed_data=True,
        ),
        stats,
    )

    # 6. Approved Vendor: vendor@handaan.local (Customer + Vendor linked to same User)
    vendor_user = _seed_verified_customer_base(
        session,
        stats,
        key="vendor",
        email="vendor@handaan.local",
        username="approved_vendor",
        first_name="Rafael",
        last_name="Dizon",
        now=now,
        reviewer_id=reviewer_id,
    )
    vendor_app = get_or_create_by_id(
        session,
        VendorApplication,
        stable_seed_uuid("vendor_app:vendor"),
        lambda: VendorApplication(
            user_id=vendor_user.id,
            application_status=VendorApplicationStatus.APPROVED,
            service_categories=["Venues", "Catering", "Entertainment"],
            service_specialties=["Weddings", "Debuts & Birthdays", "Corporate Events"],
            service_descriptions="Full-service pavilion venues, heritage catering, and live ensembles.",
            portfolio_references=[
                {
                    "fileName": "narra_estate_catalog.pdf",
                    "storagePath": "https://res.cloudinary.com/dfqsud2z/raw/upload/v1/handaan/seed/narra_catalog.pdf",
                }
            ],
            tax_identification_masked="***-***-321-000",
            tax_acknowledged=True,
            terms_accepted=True,
            submitted_at=now,
            reviewed_at=now,
            reviewer_admin_id=reviewer_id,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_unique(
        session,
        BusinessDetails,
        BusinessDetails.application_id == vendor_app.id,
        stable_seed_uuid("biz_details:vendor"),
        lambda: BusinessDetails(
            application_id=vendor_app.id,
            legal_business_name="Narra Events Estate & Kusina Group",
            business_entity_type="Corporation",
            business_address="88 Tagaytay Ridge Rd., Tagaytay City",
            operating_address="Tagaytay, Cavite & Metro Manila",
            service_coverage="CALABARZON & Metro Manila",
            years_in_operation=9,
            number_of_staff=38,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        BusinessContact,
        stable_seed_uuid("biz_contact:vendor:primary"),
        lambda: BusinessContact(
            application_id=vendor_app.id,
            contact_kind=ContactKind.PRIMARY,
            full_name="Rafael Dizon",
            role_title="Managing Director",
            main_phone="+639173000001",
            backup_phone="+639183000002",
            email="vendor@handaan.local",
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        BusinessContact,
        stable_seed_uuid("biz_contact:vendor:onsite"),
        lambda: BusinessContact(
            application_id=vendor_app.id,
            contact_kind=ContactKind.ONSITE_COORDINATOR,
            full_name="Clarisse Ramos",
            role_title="Banquet & Event-Day Lead",
            main_phone="+639173000003",
            backup_phone="+639193000004",
            email="events@narraestate.local",
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        BusinessPermit,
        stable_seed_uuid("biz_permit:vendor"),
        lambda: BusinessPermit(
            application_id=vendor_app.id,
            permit_type="SEC & Mayor's Business Permit",
            permit_number_masked="TAG-2026-****88",
            storage_reference="https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/vendor_permit.jpg",
            file_name="narra_business_permit.jpg",
            file_size_bytes=402400,
            expires_on=date(2027, 12, 31),
            is_seed_data=True,
        ),
        stats,
    )
    vendor_profile = get_or_create_by_unique(
        session,
        VendorProfile,
        VendorProfile.user_id == vendor_user.id,
        stable_seed_uuid("vendor_profile:vendor"),
        lambda: VendorProfile(
            user_id=vendor_user.id,
            approved_application_id=vendor_app.id,
            business_name="Narra Events Estate & Kusina Group",
            business_entity_type="Corporation",
            operating_address="88 Tagaytay Ridge Rd., Tagaytay City",
            service_coverage="CALABARZON & Metro Manila",
            is_active=True,
            average_rating=Decimal("4.90"),
            total_reviews=1,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_unique(
        session,
        VendorPayout,
        VendorPayout.application_id == vendor_app.id,
        stable_seed_uuid("vendor_payout:vendor"),
        lambda: VendorPayout(
            application_id=vendor_app.id,
            vendor_profile_id=vendor_profile.id,
            payout_method="Bank Transfer (UnionBank)",
            account_holder="Narra Events Estate & Kusina Group Corp.",
            secure_payout_reference="xendit_payout_ref_vendor_01",
            masked_account_number="****9044",
            verification_status=VerificationStatus.APPROVED,
            is_seed_data=True,
        ),
        stats,
    )
    if reviewer_id is not None:
        get_or_create_by_id(
            session,
            VendorReview,
            stable_seed_uuid("vendor_review:vendor"),
            lambda: VendorReview(
                application_id=vendor_app.id,
                reviewer_admin_id=reviewer_id,
                decision=ReviewDecision.APPROVED,
                reason="Verified permits and portfolio approved for marketplace.",
                reviewed_at=now,
                is_seed_data=True,
            ),
            stats,
        )

    if is_firebase_sync_enabled():
        fb = FirebaseIdentityService()
        for u, role, vapp_status, addr, phone1, phone2 in (
            (
                applicant_user,
                "customer",
                "under_review",
                "18 Katipunan Ave., Quezon City",
                "+639172000001",
                "+639182000002",
            ),
            (
                vendor_user,
                "vendor",
                "approved",
                "88 Tagaytay Ridge Rd., Tagaytay City",
                "+639173000001",
                "+639183000002",
            ),
        ):
            assert u.firebase_uid is not None
            fb.sync_user_profile(
                uid=u.firebase_uid,
                first_name=u.first_name,
                surname=u.last_name,
                email=u.email,
                username=u.username,
                role=role,
                account_status="active",
                verification_status="approved",
                vendor_application_status=vapp_status,
                marketing_opt_in=True,
            )
            key_slug = "applicant" if role == "customer" else "vendor"
            fb.sync_account_verification(
                uid=u.firebase_uid,
                residential_address=addr,
                primary_contact_number=phone1,
                backup_contact_number=phone2,
                billing_address=addr,
                id_doc_ref={
                    "fileName": f"{key_slug}_gov_id.jpg",
                    "storagePath": f"https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/{key_slug}_id.jpg",
                    "sizeBytes": 210000,
                },
                face_doc_ref={
                    "fileName": f"{key_slug}_face.jpg",
                    "storagePath": f"https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/{key_slug}_face.jpg",
                    "sizeBytes": 175000,
                },
                verification_status="approved",
            )

        assert applicant_user.firebase_uid is not None
        fb.sync_vendor_application(
            uid=applicant_user.firebase_uid,
            business_details={
                "legalBusinessName": "Litrato & Film Collective",
                "businessEntityType": "Sole Proprietorship",
                "businessOperatingAddress": "Metro Manila & Rizal",
                "yearsInOperation": 4,
                "numberOfStaff": 8,
            },
            contact_details={
                "primaryContact": {
                    "fullName": "Marco Villanueva",
                    "roleTitle": "Founder & Lead Shooter",
                    "mainNumber": "+639172000001",
                    "backupNumber": "+639182000002",
                    "email": "applicant@handaan.local",
                },
                "onsiteCoordinator": {
                    "fullName": "Bea Soriano",
                    "roleTitle": "Production Coordinator",
                    "mainNumber": "+639172000003",
                    "backupNumber": "+639192000004",
                    "email": "production@litrato.local",
                },
            },
            service_categories=["Photo & Video", "Production"],
            service_specialties=["Weddings", "Corporate Events"],
            portfolio_references=[
                {
                    "fileName": "litrato_portfolio.pdf",
                    "storagePath": "https://res.cloudinary.com/dfqsud2z/raw/upload/v1/handaan/seed/litrato_portfolio.pdf",
                    "sizeBytes": 512000,
                }
            ],
            compliance_document_references=[
                {
                    "fileName": "qc_permit_2026.jpg",
                    "storagePath": "https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/applicant_permit.jpg",
                    "sizeBytes": 312000,
                }
            ],
            tax_tin="***-***-789-000",
            payout_onboarding_reference={
                "payoutMethod": "Bank Transfer (BPI)",
                "maskedAccount": "****5612",
                "status": "submitted",
            },
            application_status="under_review",
        )

        assert vendor_user.firebase_uid is not None
        fb.sync_vendor_application(
            uid=vendor_user.firebase_uid,
            business_details={
                "legalBusinessName": "Narra Events Estate & Kusina Group",
                "businessEntityType": "Corporation",
                "businessOperatingAddress": "Tagaytay, Cavite & Metro Manila",
                "yearsInOperation": 9,
                "numberOfStaff": 38,
            },
            contact_details={
                "primaryContact": {
                    "fullName": "Rafael Dizon",
                    "roleTitle": "Managing Director",
                    "mainNumber": "+639173000001",
                    "backupNumber": "+639183000002",
                    "email": "vendor@handaan.local",
                },
                "onsiteCoordinator": {
                    "fullName": "Clarisse Ramos",
                    "roleTitle": "Banquet & Event-Day Lead",
                    "mainNumber": "+639173000003",
                    "backupNumber": "+639193000004",
                    "email": "events@narraestate.local",
                },
            },
            service_categories=["Venues", "Catering", "Entertainment"],
            service_specialties=["Weddings", "Debuts & Birthdays", "Corporate Events"],
            portfolio_references=[
                {
                    "fileName": "narra_estate_catalog.pdf",
                    "storagePath": "https://res.cloudinary.com/dfqsud2z/raw/upload/v1/handaan/seed/narra_catalog.pdf",
                    "sizeBytes": 640000,
                }
            ],
            compliance_document_references=[
                {
                    "fileName": "narra_business_permit.jpg",
                    "storagePath": "https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/vendor_permit.jpg",
                    "sizeBytes": 402400,
                }
            ],
            tax_tin="***-***-321-000",
            payout_onboarding_reference={
                "payoutMethod": "Bank Transfer (UnionBank)",
                "maskedAccount": "****9044",
                "status": "approved",
            },
            application_status="approved",
        )

    stats.details["vendor_applications"] = session.scalar(
        select(func.count(VendorApplication.id))
    ) or 0
    stats.details["vendor_profiles"] = session.scalar(
        select(func.count(VendorProfile.id))
    ) or 0
    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_vendors(session)
        stats.print_summary()


if __name__ == "__main__":
    main()
