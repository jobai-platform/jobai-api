from urllib.parse import parse_qs, urlsplit

from app.infrastructure.security.linkedin_oauth_adapter import LinkedInOAuthAdapter


def test_build_authorization_url_encodes_oauth_parameters() -> None:
    adapter = LinkedInOAuthAdapter(client_id="client/id", client_secret="secret")

    url = adapter.build_authorization_url(
        redirect_uri="https://app.example.test/oauth/callback?source=linkedin",
        state="state/with+reserved?chars",
    )

    query = parse_qs(urlsplit(url).query)
    assert query["client_id"] == ["client/id"]
    assert query["redirect_uri"] == ["https://app.example.test/oauth/callback?source=linkedin"]
    assert query["state"] == ["state/with+reserved?chars"]
    assert query["scope"] == ["openid profile email"]
