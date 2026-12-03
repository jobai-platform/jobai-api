from datetime import datetime
from urllib.parse import urlsplit

from pydantic import BaseModel, HttpUrl, field_validator

from app.core.config import settings


def _origin(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Return URL must use HTTP(S) and include a valid hostname")
    if parsed.username or parsed.password:
        raise ValueError("Return URL must not include credentials")

    host = parsed.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    port = f":{parsed.port}" if parsed.port is not None else ""
    return f"{parsed.scheme.lower()}://{host}{port}"


def _validate_checkout_return_url(value: str) -> str:
    try:
        origin = _origin(value)
        configured_origins = {_origin(configured) for configured in settings.CORS_ALLOW_ORIGINS}
    except (ValueError, TypeError) as exc:
        raise ValueError("Return URL must be a valid trusted frontend URL") from exc

    if settings.APP_ENV == "production" and urlsplit(value).scheme.lower() != "https":
        raise ValueError("Return URL must use HTTPS in production")
    if origin not in configured_origins:
        raise ValueError("Return URL origin is not a trusted frontend origin")
    return value


class BillingAddressRead(BaseModel):
    line1: str
    line2: str | None = None
    city: str
    state: str | None = None
    postal_code: str
    country: str

    model_config = {
        "from_attributes": True,
    }


class PaymentMethodSnapshotRead(BaseModel):
    stripe_payment_method_id: str | None = None
    brand: str
    last4: str
    exp_month: int
    exp_year: int
    holder_name: str | None = None
    country: str | None = None
    funding: str | None = None
    wallet: str | None = None
    masked_display: str
    expiry_display: str

    model_config = {
        "from_attributes": True,
    }


class CreateCheckoutSessionRequest(BaseModel):
    plan: str
    success_url: str
    cancel_url: str

    _validate_success_url = field_validator("success_url")(_validate_checkout_return_url)
    _validate_cancel_url = field_validator("cancel_url")(_validate_checkout_return_url)


class CreateCheckoutSessionResponse(BaseModel):
    checkout_url: HttpUrl


class StripeWebhookResponse(BaseModel):
    received: bool


class SyncStripePricesResponse(BaseModel):
    synced_count: int


class InvoiceRead(BaseModel):
    date: datetime | None = None
    amount: int | None = None
    currency: str | None = None
    status: str | None = None
    stripe_invoice_id: str | None = None
    stripe_payment_id: str | None = None
    description: str | None = None
    hosted_invoice_url: str | None = None

    model_config = {
        "from_attributes": True,
    }


class BillingHistoryRead(BaseModel):
    items: list[InvoiceRead]
    total: int
    limit: int
    offset: int
    has_more: bool

    model_config = {
        "from_attributes": True,
    }


class SubscriptionRead(BaseModel):
    """
    DTO for subscription read - used for the frontend Dashboard
    """

    user_id: str
    plan: str
    status: str
    stripe_customer_id: str | None = None
    stripe_subscription_id: str | None = None
    billing_price_id: str | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    cancel_at_period_end: bool | None = None
    canceled_at: datetime | None = None
    amount: int | None = None
    currency: str | None = None

    model_config = {
        "from_attributes": True,
    }


class BillingProfileRead(BaseModel):
    user_id: str
    stripe_customer_id: str | None = None
    contact_first_name: str | None = None
    contact_last_name: str | None = None
    contact_email: str | None = None
    contact_full_name: str | None = None
    billing_address: BillingAddressRead | None = None
    payment_method_snapshot: PaymentMethodSnapshotRead | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {
        "from_attributes": True,
    }
