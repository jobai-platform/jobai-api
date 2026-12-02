import logging
from uuid import UUID

from app.application.auth.ports import LinkedInOAuthGateway
from app.application.auth.redirect_uri import validate_linkedin_redirect_uri
from app.application.users.ports import UserRepository
from app.domain.common.exceptions import ConflictError, NotFoundError, UnauthorizedError
from app.domain.users.value_objects import LinkedInProfile

logger = logging.getLogger(__name__)


class LinkedInOAuthUseCase:
    """
    LinkedIn OAuth2 helpers for account management:
    - Build the authorization URL (CSRF state support)
    - Link a LinkedIn identity to an already-authenticated Candidate

    For the OAuth callback (code → JWT), see LinkedInCallbackUseCase.
    """

    def __init__(
        self,
        oauth_gateway: LinkedInOAuthGateway,
        user_repo: UserRepository,
        allowed_redirect_uris: tuple[str, ...] | None = None,
    ) -> None:
        self._gateway = oauth_gateway
        self._user_repo = user_repo
        self._allowed_redirect_uris = allowed_redirect_uris

    def build_authorization_url(self, redirect_uri: str, state: str) -> str:
        if self._allowed_redirect_uris is not None:
            redirect_uri = validate_linkedin_redirect_uri(redirect_uri, self._allowed_redirect_uris)
        logger.debug(
            "LinkedInOAuth.build_authorization_url: authorization URL requested",
        )
        return self._gateway.build_authorization_url(redirect_uri=redirect_uri, state=state)

    async def link_to_existing_user(
        self, *, current_user_id: UUID, code: str, redirect_uri: str
    ) -> None:
        """
        Attach a LinkedIn identity to an already-authenticated Candidate.
        Does NOT create a new user — attaches linkedin_id + avatar_url to the existing account.

        Raises:
          UnauthorizedError  — if the LinkedIn code exchange fails
          NotFoundError      — if current_user_id doesn't exist
          ConflictError      — if the linkedin_id is already attached to a different account
        """
        if self._allowed_redirect_uris is not None:
            redirect_uri = validate_linkedin_redirect_uri(redirect_uri, self._allowed_redirect_uris)
        logger.info("LinkedInOAuth.link_to_existing_user: starting code exchange")
        try:
            profile: LinkedInProfile = await self._gateway.exchange_code(code, redirect_uri)
        except Exception as exc:
            logger.warning("LinkedInOAuth.link_to_existing_user: code exchange failed — %s", exc)
            raise UnauthorizedError(
                code="linkedin_auth_failed",
                details="LinkedIn authentication failed. Please try again.",
            ) from exc

        logger.info("LinkedInOAuth.link_to_existing_user: code exchanged")

        taken = await self._user_repo.find_by_linkedin_id(profile.linkedin_id)
        if taken and taken.id != current_user_id:
            logger.warning("LinkedInOAuth.link_to_existing_user: identity already linked")
            raise ConflictError(
                code="linkedin_already_linked",
                details="This LinkedIn account is already linked to another user.",
            )

        user = await self._user_repo.get_by_id(current_user_id)
        if not user:
            raise NotFoundError(code="user_not_found", details="User not found.")

        user.attach_linkedin(profile)
        await self._user_repo.update(user.id, user)
        logger.info("LinkedInOAuth.link_to_existing_user: identity linked")
