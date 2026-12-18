from __future__ import annotations

import hmac
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol

import httpx

from app.core.config import Settings, get_settings
from app.services.errors import ProviderError


@dataclass(slots=True)
class GatewayInvoiceCreateRequest:
    external_id: str
    amount: Decimal
    currency: str
    description: str
    payer_email: str
    customer_name: str
    payment_methods: list[str] = field(default_factory=list)
    success_redirect_url: str | None = None
    failure_redirect_url: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GatewayInvoiceResult:
    invoice_id: str
    invoice_url: str
    external_id: str
    status: str
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GatewayInvoiceStatus:
    invoice_id: str
    external_id: str
    status: str
    paid_amount: Decimal | None = None
    fees_paid_amount: Decimal | None = None
    payment_method: str | None = None
    payment_channel: str | None = None
    currency: str = "PHP"
    paid_at: datetime | None = None
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GatewayRefundCreateRequest:
    reference_id: str
    amount: Decimal
    currency: str = "PHP"
    reason: str = "REQUESTED_BY_CUSTOMER"
    invoice_id: str | None = None
    payment_request_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GatewayRefundResult:
    refund_id: str
    reference_id: str
    status: str
    amount: Decimal | None = None
    currency: str = "PHP"
    failure_code: str | None = None
    raw_payload: dict[str, Any] = field(default_factory=dict)


class PaymentGatewayAdapter(Protocol):
    """Injectable payment gateway contract for Xendit sandbox and automated tests."""

    def create_invoice(self, request: GatewayInvoiceCreateRequest) -> GatewayInvoiceResult:
        ...

    def get_invoice(self, invoice_id: str) -> GatewayInvoiceStatus:
        ...

    def create_refund(self, request: GatewayRefundCreateRequest) -> GatewayRefundResult:
        ...

    def get_refund(self, refund_id: str) -> GatewayRefundResult:
        ...

    def verify_webhook_token(self, callback_token: str | None) -> bool:
        ...


def _parse_optional_decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _parse_optional_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        normalized = str(value).replace("Z", "+00:00")
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


class XenditHttpGatewayAdapter:
    """Server-to-server Xendit Invoice API adapter using environment credentials."""

    def __init__(
        self,
        settings: Settings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._http_client = http_client

    def _require_secret_key(self) -> str:
        secret_key = (self._settings.xendit_secret_key or "").strip()
        if not secret_key:
            raise ProviderError(
                "Xendit sandbox credentials are not configured on the backend server."
            )
        return secret_key

    def verify_webhook_token(self, callback_token: str | None) -> bool:
        expected = (self._settings.xendit_webhook_token or "").strip()
        if not expected or not callback_token:
            return False
        return hmac.compare_digest(callback_token.strip(), expected)

    def create_invoice(self, request: GatewayInvoiceCreateRequest) -> GatewayInvoiceResult:
        secret_key = self._require_secret_key()
        payload: dict[str, Any] = {
            "external_id": request.external_id,
            "amount": float(request.amount),
            "currency": request.currency,
            "description": request.description,
            "payer_email": request.payer_email,
            "customer": {
                "given_names": request.customer_name,
                "email": request.payer_email,
            },
            "success_redirect_url": (
                request.success_redirect_url or self._settings.xendit_success_redirect_url
            ),
            "failure_redirect_url": (
                request.failure_redirect_url or self._settings.xendit_failure_redirect_url
            ),
        }
        if request.payment_methods:
            payload["payment_methods"] = request.payment_methods
        if request.metadata:
            payload["metadata"] = request.metadata

        data = self._request("POST", "/v2/invoices", secret_key=secret_key, json=payload)
        return GatewayInvoiceResult(
            invoice_id=str(data["id"]),
            invoice_url=str(data["invoice_url"]),
            external_id=str(data.get("external_id") or request.external_id),
            status=str(data.get("status") or "PENDING").upper(),
            raw_payload=data,
        )

    def get_invoice(self, invoice_id: str) -> GatewayInvoiceStatus:
        secret_key = self._require_secret_key()
        data = self._request("GET", f"/v2/invoices/{invoice_id}", secret_key=secret_key)
        return GatewayInvoiceStatus(
            invoice_id=str(data.get("id") or invoice_id),
            external_id=str(data.get("external_id") or ""),
            status=str(data.get("status") or "PENDING").upper(),
            paid_amount=_parse_optional_decimal(
                data.get("paid_amount") or data.get("amount")
            ),
            fees_paid_amount=_parse_optional_decimal(data.get("fees_paid_amount")),
            payment_method=(
                str(data["payment_method"]) if data.get("payment_method") else None
            ),
            payment_channel=(
                str(data["payment_channel"]) if data.get("payment_channel") else None
            ),
            currency=str(data.get("currency") or "PHP"),
            paid_at=_parse_optional_datetime(data.get("paid_at")),
            raw_payload=data,
        )

    def create_refund(self, request: GatewayRefundCreateRequest) -> GatewayRefundResult:
        secret_key = self._require_secret_key()
        payload: dict[str, Any] = {
            "reference_id": request.reference_id,
            "amount": float(request.amount),
            "currency": request.currency,
            "reason": request.reason,
        }
        if request.payment_request_id:
            payload["payment_request_id"] = request.payment_request_id
        elif request.invoice_id:
            payload["invoice_id"] = request.invoice_id
        if request.metadata:
            payload["metadata"] = request.metadata

        data = self._request("POST", "/refunds", secret_key=secret_key, json=payload)
        return GatewayRefundResult(
            refund_id=str(data.get("id") or ""),
            reference_id=str(data.get("reference_id") or request.reference_id),
            status=str(data.get("status") or "PENDING").upper(),
            amount=_parse_optional_decimal(data.get("amount")),
            currency=str(data.get("currency") or request.currency),
            failure_code=(
                str(data["failure_code"]) if data.get("failure_code") else None
            ),
            raw_payload=data,
        )

    def get_refund(self, refund_id: str) -> GatewayRefundResult:
        secret_key = self._require_secret_key()
        data = self._request("GET", f"/refunds/{refund_id}", secret_key=secret_key)
        return GatewayRefundResult(
            refund_id=str(data.get("id") or refund_id),
            reference_id=str(data.get("reference_id") or ""),
            status=str(data.get("status") or "PENDING").upper(),
            amount=_parse_optional_decimal(data.get("amount")),
            currency=str(data.get("currency") or "PHP"),
            failure_code=(
                str(data["failure_code"]) if data.get("failure_code") else None
            ),
            raw_payload=data,
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        secret_key: str,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        base_url = self._settings.xendit_api_base_url.rstrip("/")
        try:
            if self._http_client is not None:
                response = self._http_client.request(
                    method,
                    f"{base_url}{path}",
                    auth=(secret_key, ""),
                    json=json,
                )
            else:
                with httpx.Client(timeout=15.0) as client:
                    response = client.request(
                        method,
                        f"{base_url}{path}",
                        auth=(secret_key, ""),
                        json=json,
                    )
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Unable to reach Xendit sandbox API: {exc}"
            ) from exc

        if response.status_code >= 400:
            detail = ""
            try:
                err_body = response.json()
                detail = str(err_body.get("message") or err_body.get("error_code") or "")
            except Exception:
                detail = response.text[:200]
            raise ProviderError(
                f"Xendit API rejected the request ({response.status_code}): {detail}".strip()
            )
        return dict(response.json())


def get_xendit_gateway() -> PaymentGatewayAdapter:
    return XenditHttpGatewayAdapter()
