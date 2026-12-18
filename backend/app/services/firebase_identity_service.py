import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Callable, Protocol

import firebase_admin
import httpx
from firebase_admin import auth as fb_auth
from firebase_admin import credentials, firestore

from app.core.config import Settings, get_settings


class IdentityProviderError(RuntimeError):
    """Raised when the external authentication provider cannot complete an operation."""


class PermanentFirebaseSyncError(IdentityProviderError):
    """Raised when retrying a Firebase synchronization operation cannot succeed."""


class PasswordResetDeliveryAdapter(Protocol):
    """Injectable transport interface for dispatching customer password-reset emails."""

    def send_password_reset_email(self, email: str) -> None: ...


class ConfiguredPasswordResetDeliveryAdapter:
    """Deterministic password-reset email delivery via SMTP or Firebase REST."""

    def __init__(
        self,
        *,
        settings: Settings,
        ensure_firebase_ready: Callable[[], None],
        http_client: httpx.Client | None = None,
        smtp_factory: Callable[..., Any] | None = None,
    ) -> None:
        self._settings = settings
        self._ensure_firebase_ready = ensure_firebase_ready
        self._http_client = http_client
        self._smtp_factory = smtp_factory or smtplib.SMTP

    def send_password_reset_email(self, email: str) -> None:
        normalized_email = email.strip().lower()
        if self._settings.has_smtp_config:
            self._send_via_smtp(normalized_email)
            return
        if self._settings.has_firebase_rest_config:
            self._send_via_firebase_rest(normalized_email)
            return
        raise IdentityProviderError(
            "Password-reset email delivery is not configured on the backend."
        )

    def _send_via_smtp(self, email: str) -> None:
        self._ensure_firebase_ready()
        try:
            reset_link = str(fb_auth.generate_password_reset_link(email))
        except fb_auth.UserNotFoundError as exc:
            raise IdentityProviderError(
                "Password-reset email delivery could not be completed by the authentication provider."
            ) from exc
        except Exception as exc:
            raise IdentityProviderError(
                "Password-reset email delivery could not generate a provider reset token."
            ) from exc

        msg = EmailMessage()
        msg["Subject"] = "Handaan Password Reset Instructions"
        msg["From"] = self._settings.smtp_from_email
        msg["To"] = email
        msg.set_content(
            "You (or an administrator on your behalf) requested a password reset for your Handaan account.\n\n"
            f"Use the following secure link to reset your password:\n{reset_link}\n\n"
            "If you did not request this change, you can safely ignore this message."
        )

        # Keep reset_link strictly inside local message construction without logging or returning it.
        del reset_link

        try:
            with self._smtp_factory(
                self._settings.smtp_host,
                self._settings.smtp_port,
                timeout=self._settings.password_reset_timeout_seconds,
            ) as smtp:
                if self._settings.smtp_use_tls:
                    smtp.ehlo()
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                if self._settings.smtp_username and self._settings.smtp_password:
                    smtp.login(
                        self._settings.smtp_username,
                        self._settings.smtp_password,
                    )
                smtp.send_message(msg)
        except (smtplib.SMTPException, OSError, TimeoutError) as exc:
            raise IdentityProviderError(
                "Password-reset email delivery failed due to mail server unavailability."
            ) from exc

    def _build_firebase_oob_url(self) -> str:
        emu_host = self._settings.firebase_auth_emulator_host
        if emu_host:
            clean_host = (
                emu_host.strip()
                .removeprefix("http://")
                .removeprefix("https://")
                .rstrip("/")
            )
            api_key = self._settings.firebase_web_api_key or "emulator-api-key"
            return (
                f"http://{clean_host}/identitytoolkit.googleapis.com/v1/"
                f"accounts:sendOobCode?key={api_key}"
            )
        return (
            "https://identitytoolkit.googleapis.com/v1/"
            f"accounts:sendOobCode?key={self._settings.firebase_web_api_key}"
        )

    def _send_via_firebase_rest(self, email: str) -> None:
        url = self._build_firebase_oob_url()
        payload = {"requestType": "PASSWORD_RESET", "email": email}
        try:
            if self._http_client is not None:
                response = self._http_client.post(
                    url,
                    json=payload,
                    timeout=self._settings.password_reset_timeout_seconds,
                )
            else:
                with httpx.Client(
                    timeout=self._settings.password_reset_timeout_seconds
                ) as client:
                    response = client.post(url, json=payload)
        except httpx.TimeoutException as exc:
            raise IdentityProviderError(
                "Password-reset email delivery timed out while contacting the authentication provider."
            ) from exc
        except httpx.HTTPError as exc:
            raise IdentityProviderError(
                "Password-reset email delivery failed while contacting the authentication provider."
            ) from exc

        if response.status_code < 200 or response.status_code >= 300:
            raise IdentityProviderError(
                "Password-reset email delivery could not be completed by the authentication provider."
            )

        try:
            body = response.json()
        except Exception as exc:
            raise IdentityProviderError(
                "Password-reset email delivery received an invalid provider response."
            ) from exc

        if (
            not isinstance(body, dict)
            or not isinstance(body.get("email"), str)
            or not body["email"].strip()
        ):
            raise IdentityProviderError(
                "Password-reset email delivery received an incomplete provider response."
            )


class FirebaseIdentityService:
    """Provisions and syncs Firebase Auth identities and Firestore dev records."""

    POLICY_VERSION = "2026-12-01"

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        delivery_adapter: PasswordResetDeliveryAdapter | None = None,
        http_client: httpx.Client | None = None,
        smtp_factory: Callable[..., Any] | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._delivery_adapter: PasswordResetDeliveryAdapter = (
            delivery_adapter
            or ConfiguredPasswordResetDeliveryAdapter(
                settings=self._settings,
                ensure_firebase_ready=self._require_initialized,
                http_client=http_client,
                smtp_factory=smtp_factory,
            )
        )

    def _require_initialized(self) -> None:
        if not self.ensure_initialized():
            raise IdentityProviderError(
                "Firebase Admin SDK is not configured. Administrator identity "
                "operations require the configured authentication provider."
            )

    def provision_admin_identity(
        self,
        *,
        email: str,
        display_name: str,
    ) -> tuple[str, str | None]:
        """Create a Firebase Auth identity without a password and issue a setup link.

        The provider owns the credential lifecycle. Handaan never receives or stores
        a plaintext password or password hash.
        """
        self._require_initialized()
        normalized_email = email.strip().lower()
        try:
            user = fb_auth.create_user(
                email=normalized_email,
                display_name=display_name.strip(),
                email_verified=False,
            )
        except fb_auth.EmailAlreadyExistsError as exc:
            raise IdentityProviderError(
                "The authentication provider already has an identity for this email."
            ) from exc

        try:
            fb_auth.set_custom_user_claims(user.uid, {"adminRole": "system_admin"})
            setup_link = fb_auth.generate_password_reset_link(normalized_email)
        except Exception:
            # Avoid leaving an orphaned identity behind when provisioning is interrupted.
            try:
                fb_auth.delete_user(user.uid)
            except Exception:
                pass
            raise

        return str(user.uid), setup_link

    def generate_admin_recovery_link(self, *, email: str) -> str:
        """Generate a provider-hosted password reset link for an administrator."""
        self._require_initialized()
        try:
            return fb_auth.generate_password_reset_link(email.strip().lower())
        except fb_auth.UserNotFoundError as exc:
            raise IdentityProviderError(
                "The authentication provider has no identity for this administrator."
            ) from exc
        except Exception as exc:
            raise IdentityProviderError(
                "The authentication provider could not generate a recovery link."
            ) from exc

    def set_admin_disabled(self, *, uid: str, disabled: bool) -> None:
        self._require_initialized()
        try:
            fb_auth.update_user(uid, disabled=disabled)
            if disabled:
                fb_auth.revoke_refresh_tokens(uid)
        except Exception as exc:
            raise IdentityProviderError(
                "Unable to synchronize administrator access with the authentication provider."
            ) from exc

    def update_admin_email(self, *, uid: str, email: str) -> None:
        self._require_initialized()
        try:
            fb_auth.update_user(uid, email=email.strip().lower(), email_verified=False)
        except Exception as exc:
            raise IdentityProviderError(
                "Unable to update the administrator email with the authentication provider."
            ) from exc

    def get_admin_identity(self, *, uid: str) -> dict[str, Any]:
        """Return the provider-side status required before restoring access."""
        self._require_initialized()
        try:
            user = fb_auth.get_user(uid)
        except fb_auth.UserNotFoundError as exc:
            raise IdentityProviderError(
                "The authentication provider no longer has an identity for this administrator."
            ) from exc
        except Exception as exc:
            raise IdentityProviderError(
                "Unable to verify administrator access with the authentication provider."
            ) from exc

        return {
            "uid": user.uid,
            "email": user.email,
            "disabled": bool(user.disabled),
            "emailVerified": bool(user.email_verified),
        }

    def delete_admin_identity(self, *, uid: str) -> None:
        """Best-effort cleanup used only to roll back failed provisioning."""
        if not self.ensure_initialized():
            return
        try:
            fb_auth.delete_user(uid)
        except Exception:
            pass

    def ensure_initialized(self) -> bool:
        """Initialize Firebase Admin SDK when credentials or emulator are configured."""
        if firebase_admin._apps:
            return True

        if self._settings.firebase_auth_emulator_host:
            os.environ.setdefault(
                "FIREBASE_AUTH_EMULATOR_HOST",
                self._settings.firebase_auth_emulator_host,
            )
            firebase_admin.initialize_app(options={"projectId": "handaan-ba515"})
            return True

        cred_path = Path(self._settings.firebase_credentials_path)
        if cred_path.exists():
            cred = credentials.Certificate(str(cred_path))
            firebase_admin.initialize_app(cred)
            return True
        return False

    def _firestore(self) -> Any:
        if not self.ensure_initialized():
            raise RuntimeError("Firebase Admin SDK is not configured.")
        return firestore.client()

    def ensure_dev_user(
        self,
        *,
        email: str,
        password: str,
        display_name: str,
        custom_claims: dict[str, str] | None = None,
    ) -> str:
        """Idempotently create or update a Firebase Auth dev user and return UID."""
        if not self.ensure_initialized():
            raise RuntimeError("Firebase Admin SDK is not configured.")

        normalized_email = email.strip().lower()
        try:
            user = fb_auth.get_user_by_email(normalized_email)
            user = fb_auth.update_user(
                user.uid,
                password=password,
                display_name=display_name,
                email_verified=True,
                disabled=False,
            )
        except fb_auth.UserNotFoundError:
            user = fb_auth.create_user(
                email=normalized_email,
                password=password,
                display_name=display_name,
                email_verified=True,
            )

        fb_auth.set_custom_user_claims(user.uid, custom_claims or {})
        return str(user.uid)

    def sync_user_profile(
        self,
        *,
        uid: str,
        first_name: str,
        surname: str,
        email: str,
        username: str,
        role: str,
        account_status: str,
        verification_status: str,
        vendor_application_status: str,
        marketing_opt_in: bool = False,
    ) -> None:
        """Idempotently sync Firestore `users/{uid}` and `usernames/{usernameLower}`."""
        db = self._firestore()
        normalized_email = email.strip().lower()
        clean_username = username.strip()
        username_lower = clean_username.lower()
        now_ts = firestore.SERVER_TIMESTAMP

        user_ref = db.collection("users").document(uid)
        existing_user = user_ref.get()
        created_at = (
            existing_user.to_dict().get("createdAt", now_ts)
            if existing_user.exists and existing_user.to_dict()
            else now_ts
        )

        user_ref.set(
            {
                "uid": uid,
                "firstName": first_name.strip(),
                "surname": surname.strip(),
                "username": clean_username,
                "usernameLower": username_lower,
                "email": normalized_email,
                "role": role,
                "accountStatus": account_status,
                "verificationStatus": verification_status,
                "vendorApplicationStatus": vendor_application_status,
                "advertisementConsent": {
                    "accepted": marketing_opt_in,
                    "policyVersion": self.POLICY_VERSION,
                    "updatedAt": now_ts,
                },
                "termsAcceptance": {
                    "accepted": True,
                    "policyVersion": self.POLICY_VERSION,
                    "acceptedAt": created_at,
                },
                "createdAt": created_at,
                "updatedAt": now_ts,
            }
        )

        db.collection("usernames").document(username_lower).set(
            {
                "uid": uid,
                "email": normalized_email,
                "username": clean_username,
                "createdAt": now_ts,
            }
        )

    def sync_administrator_profile(
        self,
        *,
        uid: str,
        first_name: str,
        surname: str,
        email: str,
        role: str,
        status: str,
        permissions: list[str],
    ) -> None:
        """Idempotently sync Firestore `administrators/{uid}` for admin sign-in."""
        db = self._firestore()
        now_ts = firestore.SERVER_TIMESTAMP
        admin_ref = db.collection("administrators").document(uid)
        existing = admin_ref.get()
        created_at = (
            existing.to_dict().get("createdAt", now_ts)
            if existing.exists and existing.to_dict()
            else now_ts
        )
        admin_ref.set(
            {
                "uid": uid,
                "firstName": first_name.strip(),
                "surname": surname.strip(),
                "email": email.strip().lower(),
                "role": role,
                "status": status,
                "permissions": permissions,
                "provisionedVia": "dev_seeder",
                "createdAt": created_at,
                "updatedAt": now_ts,
            }
        )

    def sync_account_verification(
        self,
        *,
        uid: str,
        residential_address: str,
        primary_contact_number: str,
        backup_contact_number: str,
        billing_address: str,
        id_doc_ref: dict[str, Any],
        face_doc_ref: dict[str, Any],
        verification_status: str,
    ) -> None:
        """Idempotently sync Firestore `account_verifications/{uid}`."""
        db = self._firestore()
        now_ts = firestore.SERVER_TIMESTAMP
        payload: dict[str, Any] = {
            "uid": uid,
            "residentialAddress": residential_address,
            "primaryContactNumber": primary_contact_number,
            "backupContactNumber": backup_contact_number,
            "billingAddress": billing_address,
            "identificationDocumentReference": id_doc_ref,
            "faceVerificationReference": face_doc_ref,
            "verificationStatus": verification_status,
            "submittedAt": now_ts,
            "updatedAt": now_ts,
        }
        if verification_status == "approved":
            payload["reviewedAt"] = now_ts
        db.collection("account_verifications").document(uid).set(payload)

    def sync_vendor_application(
        self,
        *,
        uid: str,
        business_details: dict[str, Any],
        contact_details: dict[str, Any],
        service_categories: list[str],
        service_specialties: list[str],
        portfolio_references: list[dict[str, Any]],
        compliance_document_references: list[dict[str, Any]],
        tax_tin: str,
        payout_onboarding_reference: dict[str, Any],
        application_status: str,
    ) -> None:
        """Idempotently sync Firestore `vendor_applications/{uid}`."""
        db = self._firestore()
        now_ts = firestore.SERVER_TIMESTAMP
        doc_ref = db.collection("vendor_applications").document(uid)
        existing = doc_ref.get()
        created_at = (
            existing.to_dict().get("createdAt", now_ts)
            if existing.exists and existing.to_dict()
            else now_ts
        )
        payload: dict[str, Any] = {
            "applicationId": uid,
            "uid": uid,
            "businessDetails": business_details,
            "contactDetails": contact_details,
            "serviceCategories": service_categories,
            "serviceSpecialties": service_specialties,
            "portfolioReferences": portfolio_references,
            "complianceDocumentReferences": compliance_document_references,
            "taxTin": tax_tin,
            "taxAcknowledged": True,
            "payoutOnboardingReference": payout_onboarding_reference,
            "termsAcceptance": {
                "accepted": True,
                "policyVersion": self.POLICY_VERSION,
                "acceptedAt": created_at,
            },
            "applicationStatus": application_status,
            "submittedAt": now_ts,
            "createdAt": created_at,
            "updatedAt": now_ts,
        }
        if application_status == "approved":
            payload["reviewedAt"] = now_ts
        doc_ref.set(payload)

    def set_user_disabled(self, *, uid: str, disabled: bool) -> None:
        """Disable or re-enable a customer/vendor Firebase Auth user."""
        self._require_initialized()
        try:
            fb_auth.update_user(uid, disabled=disabled)
            if disabled:
                fb_auth.revoke_refresh_tokens(uid)
        except fb_auth.UserNotFoundError as exc:
            raise PermanentFirebaseSyncError(
                "Firebase Auth user record does not exist."
            ) from exc
        except Exception as exc:
            raise IdentityProviderError(
                f"Unable to synchronize user access with Firebase Auth: {exc}"
            ) from exc

    def get_user_auth_state(self, *, uid: str) -> dict[str, Any] | None:
        """Inspect non-sensitive Firebase Auth status for reconciliation."""
        self._require_initialized()
        try:
            user = fb_auth.get_user(uid)
        except fb_auth.UserNotFoundError:
            return None
        except Exception as exc:
            raise IdentityProviderError(
                "Unable to inspect user state in Firebase Auth."
            ) from exc

        return {
            "uid": str(user.uid),
            "disabled": bool(user.disabled),
            "emailVerified": bool(user.email_verified),
        }

    def get_user_firestore_projections(self, *, uid: str) -> dict[str, Any]:
        """Inspect sanitized Firestore projection statuses for reconciliation."""
        try:
            db = self._firestore()
            user_snap = db.collection("users").document(uid).get()
            ver_snap = db.collection("account_verifications").document(uid).get()
            app_snap = db.collection("vendor_applications").document(uid).get()
        except Exception as exc:
            raise IdentityProviderError(
                "Unable to inspect user projections in Firestore."
            ) from exc

        user_data = (
            (user_snap.to_dict() or {}) if getattr(user_snap, "exists", False) else {}
        )
        ver_data = (
            (ver_snap.to_dict() or {}) if getattr(ver_snap, "exists", False) else {}
        )
        app_data = (
            (app_snap.to_dict() or {}) if getattr(app_snap, "exists", False) else {}
        )
        return {
            "user": {
                "exists": bool(getattr(user_snap, "exists", False)),
                "accountStatus": user_data.get("accountStatus"),
                "verificationStatus": user_data.get("verificationStatus"),
                "vendorApplicationStatus": user_data.get("vendorApplicationStatus"),
                "role": user_data.get("role"),
            },
            "accountVerification": {
                "exists": bool(getattr(ver_snap, "exists", False)),
                "verificationStatus": ver_data.get("verificationStatus"),
            },
            "vendorApplication": {
                "exists": bool(getattr(app_snap, "exists", False)),
                "applicationStatus": app_data.get("applicationStatus"),
            },
        }

    def trigger_customer_password_reset(self, *, email: str) -> None:
        """Dispatch a customer password-reset email without exposing reset links."""
        self._delivery_adapter.send_password_reset_email(email.strip().lower())

    def sync_verification_decision(
        self,
        *,
        uid: str,
        verification_status: str,
        rejection_reason: str | None,
        reviewer_uid: str | None,
    ) -> None:
        """Keep Firestore `users/{uid}` and `account_verifications/{uid}` aligned with SQL."""
        db = self._firestore()
        now_ts = firestore.SERVER_TIMESTAMP
        user_ref = db.collection("users").document(uid)
        ver_ref = db.collection("account_verifications").document(uid)

        user_updates: dict[str, Any] = {
            "verificationStatus": verification_status,
            "updatedAt": now_ts,
        }
        if verification_status == "approved":
            user_updates["accountStatus"] = "active"
        if user_ref.get().exists:
            user_ref.update(user_updates)

        if ver_ref.get().exists:
            ver_ref.update(
                {
                    "verificationStatus": verification_status,
                    "rejectionReason": rejection_reason or None,
                    "reviewedByUid": reviewer_uid,
                    "reviewedAt": now_ts,
                    "updatedAt": now_ts,
                }
            )

    def sync_vendor_application_decision(
        self,
        *,
        uid: str,
        application_status: str,
        rejection_reason: str | None,
        reviewer_uid: str | None,
    ) -> None:
        """Keep Firestore `users/{uid}` and `vendor_applications/{uid}` aligned with SQL."""
        db = self._firestore()
        now_ts = firestore.SERVER_TIMESTAMP
        user_ref = db.collection("users").document(uid)
        app_ref = db.collection("vendor_applications").document(uid)

        user_updates: dict[str, Any] = {
            "vendorApplicationStatus": application_status,
            "updatedAt": now_ts,
        }
        if application_status == "approved":
            user_updates["role"] = "vendor"
        if user_ref.get().exists:
            user_ref.update(user_updates)

        if app_ref.get().exists:
            app_ref.update(
                {
                    "applicationStatus": application_status,
                    "rejectionReason": rejection_reason or None,
                    "reviewedByUid": reviewer_uid,
                    "reviewedAt": now_ts,
                    "updatedAt": now_ts,
                }
            )
