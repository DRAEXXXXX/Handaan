from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.administration import Consent, Policy
from app.models.base import (
    AccountStatus,
    ContactKind,
    DocumentType,
    ReviewDecision,
    VerificationStatus,
)
from app.models.identity import Administrator, CustomerProfile, User
from app.models.verification import (
    AccountVerification,
    Address,
    ContactInformation,
    IdentityDocument,
    VerificationReview,
)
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


def seed_customers(session: Session) -> SeederStats:
    stats = SeederStats("seed_customers")
    now = datetime.now(timezone.utc)

    terms_policy = session.scalar(
        select(Policy).where(Policy.policy_type == "terms_and_conditions")
    )
    sys_admin = session.scalar(select(Administrator).limit(1))

    # 3. Unverified Customer: customer@handaan.local
    unverified_uid = resolve_dev_firebase_uid(
        email="customer@handaan.local",
        display_name="Carlo Mendoza",
        seed_key="user:customer",
    )
    unverified_user = get_or_create_by_unique(
        session,
        User,
        User.email == "customer@handaan.local",
        stable_seed_uuid("user:customer"),
        lambda: User(
            firebase_uid=unverified_uid,
            email="customer@handaan.local",
            username="customer_dev",
            first_name="Carlo",
            last_name="Mendoza",
            account_status=AccountStatus.UNVERIFIED,
            email_verified=True,
            phone_verified=False,
            is_seed_data=True,
        ),
        stats,
        updater=make_user_sync_updater(
            firebase_uid=unverified_uid,
            username="customer_dev",
            first_name="Carlo",
            last_name="Mendoza",
            account_status=AccountStatus.UNVERIFIED,
            email_verified=True,
            phone_verified=False,
        ),
    )
    get_or_create_by_unique(
        session,
        CustomerProfile,
        CustomerProfile.user_id == unverified_user.id,
        stable_seed_uuid("cust_profile:customer"),
        lambda: CustomerProfile(
            user_id=unverified_user.id,
            display_name="Carlo Mendoza",
            verification_status=VerificationStatus.UNVERIFIED,
            marketing_opt_in=False,
            is_seed_data=True,
        ),
        stats,
    )

    # 4. Verified Customer: verified@handaan.local
    verified_uid = resolve_dev_firebase_uid(
        email="verified@handaan.local",
        display_name="Elena Bautista",
        seed_key="user:verified",
    )
    verified_user = get_or_create_by_unique(
        session,
        User,
        User.email == "verified@handaan.local",
        stable_seed_uuid("user:verified"),
        lambda: User(
            firebase_uid=verified_uid,
            email="verified@handaan.local",
            username="verified_customer",
            first_name="Elena",
            last_name="Bautista",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
            is_seed_data=True,
        ),
        stats,
        updater=make_user_sync_updater(
            firebase_uid=verified_uid,
            username="verified_customer",
            first_name="Elena",
            last_name="Bautista",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
        ),
    )
    get_or_create_by_unique(
        session,
        CustomerProfile,
        CustomerProfile.user_id == verified_user.id,
        stable_seed_uuid("cust_profile:verified"),
        lambda: CustomerProfile(
            user_id=verified_user.id,
            display_name="Elena Bautista",
            verification_status=VerificationStatus.APPROVED,
            marketing_opt_in=True,
            is_seed_data=True,
        ),
        stats,
    )

    verified_kyc = get_or_create_by_id(
        session,
        AccountVerification,
        stable_seed_uuid("kyc:verified"),
        lambda: AccountVerification(
            user_id=verified_user.id,
            verification_status=VerificationStatus.APPROVED,
            face_verification_reference="https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/verified_face.jpg",
            face_verification_result="matched",
            submitted_at=now,
            reviewed_at=now,
            reviewer_admin_id=sys_admin.id if sys_admin else None,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        ContactInformation,
        stable_seed_uuid("kyc_contact:verified:primary"),
        lambda: ContactInformation(
            verification_id=verified_kyc.id,
            contact_kind=ContactKind.PRIMARY,
            phone_number="+639171000001",
            network_provider="Globe",
            is_verified=True,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        ContactInformation,
        stable_seed_uuid("kyc_contact:verified:backup"),
        lambda: ContactInformation(
            verification_id=verified_kyc.id,
            contact_kind=ContactKind.BACKUP,
            phone_number="+639181000002",
            network_provider="Smart",
            is_verified=False,
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        Address,
        stable_seed_uuid("kyc_addr:verified:residential"),
        lambda: Address(
            verification_id=verified_kyc.id,
            address_type="residential",
            street_line="42 Sampaguita St.",
            barangay="Kapitolyo",
            city="Pasig City",
            province="Metro Manila",
            postal_code="1603",
            is_seed_data=True,
        ),
        stats,
    )
    get_or_create_by_id(
        session,
        IdentityDocument,
        stable_seed_uuid("kyc_doc:verified:id"),
        lambda: IdentityDocument(
            verification_id=verified_kyc.id,
            document_type=DocumentType.GOVERNMENT_ID,
            document_number_masked="****-****-8912",
            storage_reference="https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/verified_id.jpg",
            file_name="ph_national_id_sample.jpg",
            mime_type="image/jpeg",
            file_size_bytes=245760,
            is_seed_data=True,
        ),
        stats,
    )

    if sys_admin is not None:
        get_or_create_by_id(
            session,
            VerificationReview,
            stable_seed_uuid("kyc_review:verified"),
            lambda: VerificationReview(
                verification_id=verified_kyc.id,
                reviewer_admin_id=sys_admin.id,
                decision=ReviewDecision.APPROVED,
                reason="Synthetic seed verification approved.",
                reviewed_at=now,
                is_seed_data=True,
            ),
            stats,
        )

    if terms_policy is not None:
        for key, u in [("customer", unverified_user), ("verified", verified_user)]:
            get_or_create_by_id(
                session,
                Consent,
                stable_seed_uuid(f"consent:{key}:terms"),
                lambda usr=u: Consent(
                    user_id=usr.id,
                    policy_id=terms_policy.id,
                    consent_given=True,
                    source_channel="seed_script",
                    is_seed_data=True,
                ),
                stats,
            )

    if is_firebase_sync_enabled():
        fb = FirebaseIdentityService()
        fb.sync_user_profile(
            uid=unverified_uid,
            first_name="Carlo",
            surname="Mendoza",
            email="customer@handaan.local",
            username="customer_dev",
            role="customer",
            account_status="unverified",
            verification_status="not_submitted",
            vendor_application_status="not_applied",
            marketing_opt_in=False,
        )
        fb.sync_user_profile(
            uid=verified_uid,
            first_name="Elena",
            surname="Bautista",
            email="verified@handaan.local",
            username="verified_customer",
            role="customer",
            account_status="active",
            verification_status="approved",
            vendor_application_status="not_applied",
            marketing_opt_in=True,
        )
        fb.sync_account_verification(
            uid=verified_uid,
            residential_address="42 Sampaguita St., Kapitolyo, Pasig City",
            primary_contact_number="+639171000001",
            backup_contact_number="+639181000002",
            billing_address="42 Sampaguita St., Kapitolyo, Pasig City",
            id_doc_ref={
                "fileName": "ph_national_id_sample.jpg",
                "storagePath": "https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/verified_id.jpg",
                "sizeBytes": 245760,
            },
            face_doc_ref={
                "fileName": "verified_face.jpg",
                "storagePath": "https://res.cloudinary.com/dfqsud2z/image/upload/v1/handaan/seed/verified_face.jpg",
                "sizeBytes": 182400,
            },
            verification_status="approved",
        )

    stats.details["customer_profiles"] = session.scalar(
        select(func.count(CustomerProfile.id))
    ) or 0
    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_customers(session)
        stats.print_summary()


if __name__ == "__main__":
    main()
