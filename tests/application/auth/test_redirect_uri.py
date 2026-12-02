import pytest

from app.application.auth.redirect_uri import validate_linkedin_redirect_uri
from app.domain.common.exceptions import BadRequestError


@pytest.mark.parametrize(
    "uri",
    [
        "http://localhost:5001/api/v1/auth/linkedin/callback",
        "http://localhost:3000/auth/linkedin/callback",
        "http://127.0.0.1:3000/auth/linkedin/callback",
    ],
)
def test_validate_linkedin_redirect_uri_accepts_api_and_frontend_callbacks(uri: str) -> None:
    allowed_uris = (
        "http://localhost:5001/api/v1/auth/linkedin/callback",
        "http://localhost:3000/auth/linkedin/callback",
        "http://127.0.0.1:3000/auth/linkedin/callback",
    )

    assert validate_linkedin_redirect_uri(uri, allowed_uris) == uri


def test_validate_linkedin_redirect_uri_rejects_malformed_uri() -> None:
    with pytest.raises(BadRequestError, match="invalid_redirect_uri"):
        validate_linkedin_redirect_uri("https://[", ("https://api.preview.test/callback",))


@pytest.mark.parametrize(
    "uri",
    [
        "https://attacker.example/callback",
        "javascript:alert(1)",
        "https://api.preview.test/callback#fragment",
        "https://user:password@api.preview.test/callback",
    ],
)
def test_validate_linkedin_redirect_uri_rejects_untrusted_uri(uri: str) -> None:
    with pytest.raises(BadRequestError, match="invalid_redirect_uri"):
        validate_linkedin_redirect_uri(uri, ("https://api.preview.test/api/v1/auth/linkedin/callback",))
