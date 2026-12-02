from collections.abc import Iterable
from urllib.parse import urlsplit

from app.domain.common.exceptions import BadRequestError


def validate_linkedin_redirect_uri(redirect_uri: str, allowed_redirect_uris: Iterable[str]) -> str:
    """Accept only an explicitly configured HTTPS/HTTP OAuth redirect URI."""
    candidate = redirect_uri.strip()
    try:
        parsed = urlsplit(candidate)
    except ValueError as exc:
        raise BadRequestError(
            code="invalid_redirect_uri",
            details="The LinkedIn redirect URI is not allowed for this environment.",
        ) from exc
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or candidate not in {uri.strip() for uri in allowed_redirect_uris}
    ):
        raise BadRequestError(
            code="invalid_redirect_uri",
            details="The LinkedIn redirect URI is not allowed for this environment.",
        )
    return candidate
