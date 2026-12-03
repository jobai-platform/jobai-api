import pytest

from app.core.config import settings
from app.presentation.api.v1.schemas.billing import CreateCheckoutSessionRequest


def test_checkout_request_accepts_a_configured_frontend_origin(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "develop")
    monkeypatch.setattr(settings, "CORS_ALLOW_ORIGINS", ["https://app.jobai.test"])

    request = CreateCheckoutSessionRequest(
        plan="pro",
        success_url="https://app.jobai.test/billing/success?session_id={CHECKOUT_SESSION_ID}",
        cancel_url="https://app.jobai.test/billing/cancel",
    )

    assert request.success_url.startswith("https://app.jobai.test/")


@pytest.mark.parametrize(
    "return_url",
    [
        "https://evil.example/success",
        "ftp://app.jobai.test/success",
        "/billing/success",
        "https://user:password@app.jobai.test/success",
        "https://app.jobai.test:invalid/success",
    ],
)
def test_checkout_request_rejects_untrusted_or_malformed_return_urls(monkeypatch, return_url):
    monkeypatch.setattr(settings, "APP_ENV", "develop")
    monkeypatch.setattr(settings, "CORS_ALLOW_ORIGINS", ["https://app.jobai.test"])

    with pytest.raises(ValueError):
        CreateCheckoutSessionRequest(
            plan="pro",
            success_url=return_url,
            cancel_url="https://app.jobai.test/billing/cancel",
        )


def test_checkout_request_rejects_http_in_production(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "CORS_ALLOW_ORIGINS", ["https://app.jobai.test"])

    with pytest.raises(ValueError):
        CreateCheckoutSessionRequest(
            plan="pro",
            success_url="http://app.jobai.test/billing/success",
            cancel_url="https://app.jobai.test/billing/cancel",
        )


def test_checkout_request_accepts_https_in_production(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "CORS_ALLOW_ORIGINS", ["https://app.jobai.test"])

    request = CreateCheckoutSessionRequest(
        plan="pro",
        success_url="https://app.jobai.test/billing/success",
        cancel_url="https://app.jobai.test/billing/cancel",
    )

    assert request.cancel_url == "https://app.jobai.test/billing/cancel"
