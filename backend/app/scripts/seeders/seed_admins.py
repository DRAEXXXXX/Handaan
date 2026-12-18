import hashlib
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import session_scope
from app.models.administration import Policy, SystemConfiguration
from app.models.base import AccountStatus, AdminRoleType, AdminStatus
from app.models.identity import (
    AdminAuditLog,
    Administrator,
    Permission,
    Role,
    RolePermission,
    User,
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

PERMISSIONS = [
    ("manage_admins", "Manage Administrators", "Invite, suspend, and reactivate System Admins."),
    ("review_verifications", "Review Verifications", "Review and decide customer KYC submissions."),
    ("review_vendor_applications", "Review Vendor Applications", "Review and decide vendor onboarding applications."),
    ("view_audit_logs", "View Audit Logs", "Inspect administrative audit logs."),
]


def seed_admins(session: Session) -> SeederStats:
    stats = SeederStats("seed_admins")

    # Roles & Permissions
    perm_objs: dict[str, Permission] = {}
    for code, name, desc in PERMISSIONS:
        perm_objs[code] = get_or_create_by_unique(
            session,
            Permission,
            Permission.code == code,
            stable_seed_uuid(f"perm:{code}"),
            lambda c=code, n=name, d=desc: Permission(
                code=c,
                name=n,
                description=d,
                is_seed_data=True,
            ),
            stats,
        )

    super_role = get_or_create_by_unique(
        session,
        Role,
        Role.name == "super_admin",
        stable_seed_uuid("role:super_admin"),
        lambda: Role(
            name="super_admin",
            display_name="Super Admin",
            description="Highest administrative authority.",
            is_system=True,
            is_seed_data=True,
        ),
        stats,
    )
    sys_role = get_or_create_by_unique(
        session,
        Role,
        Role.name == "system_admin",
        stable_seed_uuid("role:system_admin"),
        lambda: Role(
            name="system_admin",
            display_name="System Admin",
            description="Reviews customer verifications and vendor applications.",
            is_system=True,
            is_seed_data=True,
        ),
        stats,
    )

    for code, perm in perm_objs.items():
        get_or_create_by_id(
            session,
            RolePermission,
            stable_seed_uuid(f"rp:super_admin:{code}"),
            lambda r=super_role, p=perm: RolePermission(
                role_id=r.id,
                permission_id=p.id,
                is_seed_data=True,
            ),
            stats,
        )

    for code in ("review_verifications", "review_vendor_applications"):
        perm = perm_objs[code]
        get_or_create_by_id(
            session,
            RolePermission,
            stable_seed_uuid(f"rp:system_admin:{code}"),
            lambda r=sys_role, p=perm: RolePermission(
                role_id=r.id,
                permission_id=p.id,
                is_seed_data=True,
            ),
            stats,
        )

    # 1. Super Admin account
    super_fb_uid = resolve_dev_firebase_uid(
        email="superadmin@handaan.local",
        display_name="Handaan Super Admin",
        seed_key="user:superadmin",
        custom_claims={"adminRole": "super_admin"},
    )
    super_user = get_or_create_by_unique(
        session,
        User,
        User.email == "superadmin@handaan.local",
        stable_seed_uuid("user:superadmin"),
        lambda: User(
            firebase_uid=super_fb_uid,
            email="superadmin@handaan.local",
            username="superadmin",
            first_name="Super",
            last_name="Admin",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
            is_seed_data=True,
        ),
        stats,
        updater=make_user_sync_updater(
            firebase_uid=super_fb_uid,
            username="superadmin",
            first_name="Super",
            last_name="Admin",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
        ),
    )
    super_admin = get_or_create_by_unique(
        session,
        Administrator,
        Administrator.user_id == super_user.id,
        stable_seed_uuid("admin:superadmin"),
        lambda: Administrator(
            user_id=super_user.id,
            role_id=super_role.id,
            admin_role=AdminRoleType.SUPER_ADMIN,
            status=AdminStatus.ACTIVE,
            is_seed_data=True,
        ),
        stats,
    )

    # 2. System Admin account
    sys_fb_uid = resolve_dev_firebase_uid(
        email="admin@handaan.local",
        display_name="Handaan System Admin",
        seed_key="user:admin",
        custom_claims={"adminRole": "system_admin"},
    )
    sys_user = get_or_create_by_unique(
        session,
        User,
        User.email == "admin@handaan.local",
        stable_seed_uuid("user:admin"),
        lambda: User(
            firebase_uid=sys_fb_uid,
            email="admin@handaan.local",
            username="sysadmin",
            first_name="System",
            last_name="Admin",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
            is_seed_data=True,
        ),
        stats,
        updater=make_user_sync_updater(
            firebase_uid=sys_fb_uid,
            username="sysadmin",
            first_name="System",
            last_name="Admin",
            account_status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=True,
        ),
    )
    sys_admin = get_or_create_by_unique(
        session,
        Administrator,
        Administrator.user_id == sys_user.id,
        stable_seed_uuid("admin:sysadmin"),
        lambda: Administrator(
            user_id=sys_user.id,
            role_id=sys_role.id,
            admin_role=AdminRoleType.SYSTEM_ADMIN,
            status=AdminStatus.ACTIVE,
            invited_by_admin_id=super_admin.id,
            is_seed_data=True,
        ),
        stats,
    )

    if is_firebase_sync_enabled():
        fb = FirebaseIdentityService()
        fb.sync_user_profile(
            uid=super_fb_uid,
            first_name="Super",
            surname="Admin",
            email="superadmin@handaan.local",
            username="superadmin",
            role="customer",
            account_status="active",
            verification_status="approved",
            vendor_application_status="not_applied",
        )
        fb.sync_administrator_profile(
            uid=super_fb_uid,
            first_name="Super",
            surname="Admin",
            email="superadmin@handaan.local",
            role="super_admin",
            status="active",
            permissions=["*"],
        )
        fb.sync_user_profile(
            uid=sys_fb_uid,
            first_name="System",
            surname="Admin",
            email="admin@handaan.local",
            username="sysadmin",
            role="customer",
            account_status="active",
            verification_status="approved",
            vendor_application_status="not_applied",
        )
        fb.sync_administrator_profile(
            uid=sys_fb_uid,
            first_name="System",
            surname="Admin",
            email="admin@handaan.local",
            role="system_admin",
            status="active",
            permissions=["review_verifications", "review_vendor_applications"],
        )

    # Sample Policies & System Configurations
    for ptype, ver, title in [
        ("terms_and_conditions", "2026-12-01", "Handaan Terms and Conditions"),
        ("privacy_policy", "2026-12-01", "Handaan Privacy Policy"),
        ("advertisement_consent", "2026-12-01", "Promotional Communications Consent"),
        ("vendor_agreement", "2026-12-01", "Handaan Vendor Partner Agreement"),
    ]:
        get_or_create_by_id(
            session,
            Policy,
            stable_seed_uuid(f"policy:{ptype}:{ver}"),
            lambda pt=ptype, v=ver, t=title: Policy(
                policy_type=pt,
                version=v,
                title=t,
                content_summary=f"Development policy summary for {t}.",
                is_active=True,
                is_seed_data=True,
            ),
            stats,
        )

    for cfg_key, cfg_val, val_type, desc in [
        ("platform_fee_percent", "10.00", "decimal", "Standard marketplace fee percentage"),
        ("default_currency", "PHP", "string", "Default settlement currency"),
    ]:
        get_or_create_by_unique(
            session,
            SystemConfiguration,
            SystemConfiguration.config_key == cfg_key,
            stable_seed_uuid(f"config:{cfg_key}"),
            lambda k=cfg_key, v=cfg_val, vt=val_type, d=desc: SystemConfiguration(
                config_key=k,
                config_value=v,
                value_type=vt,
                description=d,
                is_public=True,
                is_seed_data=True,
            ),
            stats,
        )

    # Sample administrative audit log
    get_or_create_by_id(
        session,
        AdminAuditLog,
        stable_seed_uuid("audit:seed_sysadmin_provisioned"),
        lambda: AdminAuditLog(
            administrator_id=super_admin.id,
            action="SYSTEM_ADMIN_PROVISIONED",
            target_entity="administrator",
            target_id=str(sys_admin.id),
            previous_state="none",
            new_state="active",
            reason=hashlib.sha256(b"seed-initial-admin").hexdigest()[:16],
            is_seed_data=True,
        ),
        stats,
    )

    stats.details["administrators"] = session.scalar(
        select(func.count(Administrator.id))
    ) or 0
    return stats


def main() -> None:
    ensure_safe_seed_environment()
    with session_scope() as session:
        stats = seed_admins(session)
        stats.print_summary()


if __name__ == "__main__":
    main()
