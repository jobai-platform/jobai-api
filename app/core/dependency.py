from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ai_analysis.ports import (
    AIAnalysisPipelinePort,
    AIAnalysisRepository,
    JobPostingIndexAuthorizer,
    VectorStorePort,
)
from app.application.ai_analysis.use_cases import (
    AnalyzeJobDescriptionUseCase,
    ComputeMatchScoreUseCase,
    GenerateEmbeddingsUseCase,
    GenerateLLMCompletionUseCase,
    GetAnalysisUseCase,
    GetCandidateJobMatchesUseCase,
    IndexCandidateProfileUseCase,
    IndexJobPostingUseCase,
)
from app.application.auth.linkedin_callback_use_case import LinkedInCallbackUseCase
from app.application.auth.linkedin_oauth_use_case import LinkedInOAuthUseCase
from app.application.auth.ports import (
    IEmailGateway,
    PasswordResetTokenRepository,
    RefreshTokenRepository,
)
from app.application.auth.use_cases import (
    ForgotPasswordUseCase,
    LogoutUseCase,
    RefreshTokenUseCase,
    RegisterUseCase,
    ResetPasswordUseCase,
)
from app.application.billing.ports import (
    BillingGateway,
    BillingPriceRepository,
    BillingProfileRepository,
    InvoiceRepository,
    SubscriptionRepository,
)
from app.application.billing.use_cases import (
    AssignFreemiumOnSignupUseCase,
    CreateCheckoutSessionUseCase,
    GetBillingHistoryUseCase,
    GetBillingProfileUseCase,
    HandleStripeWebhookUseCase,
    SyncStripePricesUseCase,
)
from app.application.job_search.application_use_cases import (
    CreateApplicationUseCase,
    GetApplicationUseCase,
    ListCandidateApplicationsUseCase,
)
from app.application.job_search.job_posting_lifecycle_use_cases import (
    RestoreJobPostingUseCase,
    SoftDeleteJobPostingUseCase,
)
from app.application.job_search.job_posting_read_use_cases import GetJobPostingUseCase
from app.application.job_search.ports import (
    ApplicationRepository,
    JobPostingEmbeddingInvalidator,
    JobPostingLifecycleAuthorizer,
    JobPostingRepository,
    JobScraperGateway,
    SearchAgentRepository,
)
from app.application.job_search.search_agent_use_cases import (
    CreateSearchAgentUseCase,
    DeleteSearchAgentUseCase,
    GetSearchAgentUseCase,
    RunSearchAgentUseCase,
    UpdateSearchAgentUseCase,
)
from app.application.job_search.use_cases import SearchJobsUseCase
from app.application.storage.ports import StorageGateway
from app.application.users.candidate_profile_ports import CandidateProfileRepository
from app.application.users.candidate_profile_use_cases import (
    GetCandidateProfileUseCase,
    UpsertCandidateProfileUseCase,
)
from app.application.users.cv_use_cases import DeleteCVUseCase, DownloadCVUseCase, UploadCVUseCase
from app.application.users.ports import BusinessAccountRepository, UserRepository
from app.application.users.use_cases import CreateCandidateWithFreemiumUseCase, UserService
from app.core.config import settings
from app.domain.ai_analysis.ports import EmbeddingPort, LLMGatewayPort
from app.domain.ai_analysis.services.model_router import ModelRouter
from app.domain.ai_analysis.value_objects import ProviderConfig
from app.infrastructure.ai.job_posting_index_authorizer import (
    BusinessAccountJobPostingIndexAuthorizer,
)
from app.infrastructure.billing.stripe_gateway import StripeGateway
from app.infrastructure.config.database import get_async_session
from app.infrastructure.email.resend_gateway import ResendEmailSender
from app.infrastructure.persistence.repositories.ai_analysis_sqlalchemy import (
    SQLAlchemyAIAnalysisRepository,
)
from app.infrastructure.persistence.repositories.application_sqlalchemy import (
    ApplicationSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.billing_price_sqlalchemy import (
    BillingPriceSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.billing_profile_sqlalchemy import (
    BillingProfileSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.business_account_sqlalchemy import (
    BusinessAccountSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.candidate_profile_sqlalchemy import (
    SQLAlchemyCandidateProfileRepository,
)
from app.infrastructure.persistence.repositories.invoice_sqlalchemy import (
    InvoiceSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.job_posting_sqlalchemy import (
    JobPostingSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.password_reset_token_sqlalchemy import (
    SQLAlchemyPasswordResetTokenRepository,
)
from app.infrastructure.persistence.repositories.refresh_token_sqlalchemy import (
    SQLAlchemyRefreshTokenRepository,
)
from app.infrastructure.persistence.repositories.search_agent_sqlalchemy import (
    SQLAlchemySearchAgentRepository,
)
from app.infrastructure.persistence.repositories.subscription_sqlalchemy import (
    SubscriptionSQLAlchemyRepository,
)
from app.infrastructure.persistence.repositories.user_sqlalchemy import SqlAlchemyUserRepository
from app.infrastructure.persistence.transaction_manager import SQLAlchemyTransactionManager
from app.infrastructure.security.jwt_service import JWTTokenServiceAdapter
from app.infrastructure.security.linkedin_oauth_adapter import LinkedInOAuthAdapter
from app.infrastructure.security.password_service import PasswordServiceAdapter

DbSession = Annotated[AsyncSession, Depends(get_async_session)]


# ---------------------------------------------------------------------------
# Users - factories
# ---------------------------------------------------------------------------
def get_user_repository(
    session: DbSession,
) -> UserRepository:
    return SqlAlchemyUserRepository(session=session)


def get_business_account_repository(session: DbSession) -> BusinessAccountRepository:
    return BusinessAccountSQLAlchemyRepository(session=session)


def get_refresh_token_repository(
    session: DbSession,
) -> RefreshTokenRepository:
    return SQLAlchemyRefreshTokenRepository(session=session)


def get_password_reset_token_repository(
    session: DbSession,
) -> PasswordResetTokenRepository:
    return SQLAlchemyPasswordResetTokenRepository(session=session)


async def get_email_gateway() -> AsyncIterator[IEmailGateway]:
    sender = ResendEmailSender(
        app_env=settings.APP_ENV,
        from_email=settings.RESEND_FROM_EMAIL,
        timeout=settings.RESEND_TIMEOUT,
    )
    try:
        yield sender
    finally:
        await sender.aclose()


def get_forgot_password_use_case(
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
    token_repo: Annotated[
        PasswordResetTokenRepository,
        Depends(get_password_reset_token_repository),
    ],
    email_gateway: Annotated[IEmailGateway, Depends(get_email_gateway)],
) -> ForgotPasswordUseCase:
    return ForgotPasswordUseCase(
        user_repo=user_repo,
        email_gateway=email_gateway,
        token_repo=token_repo,
        signing_key=settings.PASSWORD_RESET_SIGNING_KEY,
    )


def get_reset_password_use_case(
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
    token_repo: Annotated[
        PasswordResetTokenRepository,
        Depends(get_password_reset_token_repository),
    ],
) -> ResetPasswordUseCase:
    return ResetPasswordUseCase(
        user_repo=user_repo,
        token_repo=token_repo,
        password_hasher=PasswordServiceAdapter(),
        signing_key=settings.PASSWORD_RESET_SIGNING_KEY,
    )


def get_refresh_token_use_case(
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
    refresh_token_repo: Annotated[RefreshTokenRepository, Depends(get_refresh_token_repository)],
) -> RefreshTokenUseCase:
    return RefreshTokenUseCase(
        user_repo=user_repo,
        token_service=JWTTokenServiceAdapter(),
        refresh_token_repo=refresh_token_repo,
    )


def get_logout_use_case(
    refresh_token_repo: Annotated[RefreshTokenRepository, Depends(get_refresh_token_repository)],
) -> LogoutUseCase:
    return LogoutUseCase(
        refresh_token_repo=refresh_token_repo,
    )


# ---------------------------------------------------------------------------
# Candidate Profile - factories
# ---------------------------------------------------------------------------
def get_candidate_profile_repository(session: DbSession) -> CandidateProfileRepository:
    return SQLAlchemyCandidateProfileRepository(session=session)


def get_candidate_profile_use_case(
    repo: Annotated[CandidateProfileRepository, Depends(get_candidate_profile_repository)],
) -> GetCandidateProfileUseCase:
    return GetCandidateProfileUseCase(repo=repo)


def get_upsert_candidate_profile_use_case(
    repo: Annotated[CandidateProfileRepository, Depends(get_candidate_profile_repository)],
) -> UpsertCandidateProfileUseCase:
    return UpsertCandidateProfileUseCase(repo=repo)


def get_storage_gateway() -> StorageGateway:
    from app.infrastructure.storage.s3_gateway import S3StorageGateway

    return S3StorageGateway()


def get_user_service(
    repo: Annotated[UserRepository, Depends(get_user_repository)],
    profile_repo: Annotated[CandidateProfileRepository, Depends(get_candidate_profile_repository)],
    storage: Annotated[StorageGateway, Depends(get_storage_gateway)],
) -> UserService:
    return UserService(
        user_repo=repo,
        pwd_hasher=PasswordServiceAdapter(),
        profile_repo=profile_repo,
        storage=storage,
        avatar_bucket=settings.S3_BUCKET_AVATARS,
    )


# ---------------------------------------------------------------------------
# Billing - factories
# ---------------------------------------------------------------------------
def get_subscription_repository(
    session: DbSession,
) -> SubscriptionRepository:
    return SubscriptionSQLAlchemyRepository(session=session)


def get_billing_price_repository(
    session: DbSession,
) -> BillingPriceRepository:
    return BillingPriceSQLAlchemyRepository(session=session)


def get_billing_profile_repository(
    session: DbSession,
) -> BillingProfileRepository:
    return BillingProfileSQLAlchemyRepository(session=session)


def get_invoice_repository(session: DbSession) -> InvoiceRepository:
    return InvoiceSQLAlchemyRepository(session=session)


def get_billing_gateway() -> BillingGateway:
    return StripeGateway()


def get_transaction_manager(session: DbSession) -> SQLAlchemyTransactionManager:
    return SQLAlchemyTransactionManager(session=session)


def get_assign_freemium_on_signup_use_case(
    subscription_repository: Annotated[
        SubscriptionRepository,
        Depends(get_subscription_repository),
    ],
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    billing_price_repository: Annotated[
        BillingPriceRepository,
        Depends(get_billing_price_repository),
    ],
    billing_gateway: Annotated[BillingGateway, Depends(get_billing_gateway)],
    transaction_manager: Annotated[
        SQLAlchemyTransactionManager,
        Depends(get_transaction_manager),
    ],
) -> AssignFreemiumOnSignupUseCase:
    return AssignFreemiumOnSignupUseCase(
        subscription_repository=subscription_repository,
        user_repository=user_repository,
        billing_price_repository=billing_price_repository,
        billing_gateway=billing_gateway,
        transaction_manager=transaction_manager,
    )


def get_create_candidate_with_freemium_use_case(
    user_service: Annotated[UserService, Depends(get_user_service)],
    freemium: Annotated[
        AssignFreemiumOnSignupUseCase,
        Depends(get_assign_freemium_on_signup_use_case),
    ],
) -> CreateCandidateWithFreemiumUseCase:
    return CreateCandidateWithFreemiumUseCase(
        user_service=user_service,
        freemium_use_case=freemium,
    )


def get_register_use_case(
    candidate_provisioner: Annotated[
        CreateCandidateWithFreemiumUseCase,
        Depends(get_create_candidate_with_freemium_use_case),
    ],
    refresh_token_repo: Annotated[RefreshTokenRepository, Depends(get_refresh_token_repository)],
) -> RegisterUseCase:
    return RegisterUseCase(
        user_service=None,
        token_service=JWTTokenServiceAdapter(),
        refresh_token_repo=refresh_token_repo,
        candidate_provisioner=candidate_provisioner,
    )


def get_create_checkout_session_use_case(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    billing_gateway: Annotated[BillingGateway, Depends(get_billing_gateway)],
    subscription_repository: Annotated[
        SubscriptionRepository,
        Depends(get_subscription_repository),
    ],
) -> CreateCheckoutSessionUseCase:
    return CreateCheckoutSessionUseCase(
        user_repository=user_repository,
        billing_gateway=billing_gateway,
        subscription_repository=subscription_repository,
    )


def get_billing_history_use_case(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    invoice_repository: Annotated[InvoiceRepository, Depends(get_invoice_repository)],
) -> GetBillingHistoryUseCase:
    return GetBillingHistoryUseCase(
        user_repository=user_repository,
        invoice_repository=invoice_repository,
    )


def get_billing_profile_use_case(
    billing_profile_repository: Annotated[
        BillingProfileRepository,
        Depends(get_billing_profile_repository),
    ],
) -> GetBillingProfileUseCase:
    return GetBillingProfileUseCase(billing_profile_repository=billing_profile_repository)


def get_handle_stripe_webhook_use_case(
    subscription_repository: Annotated[
        SubscriptionRepository,
        Depends(get_subscription_repository),
    ],
) -> HandleStripeWebhookUseCase:
    return HandleStripeWebhookUseCase(subscription_repository=subscription_repository)


def get_sync_stripe_prices_use_case(
    billing_gateway: Annotated[BillingGateway, Depends(get_billing_gateway)],
    billing_price_repository: Annotated[
        BillingPriceRepository,
        Depends(get_billing_price_repository),
    ],
) -> SyncStripePricesUseCase:
    return SyncStripePricesUseCase(
        billing_gateway=billing_gateway,
        billing_price_repository=billing_price_repository,
    )


# ---------------------------------------------------------------------------
# Job Search - factories
# ---------------------------------------------------------------------------
def get_job_scraper_gateway() -> JobScraperGateway:
    from app.infrastructure.job_search.linkedin_scraper_adapter import LinkedInJobsScraperAdapter

    return LinkedInJobsScraperAdapter()


def get_job_posting_repository(session: DbSession) -> JobPostingRepository:
    return JobPostingSQLAlchemyRepository(session=session)


def get_application_repository(session: DbSession) -> ApplicationRepository:
    return ApplicationSQLAlchemyRepository(session=session)


def get_create_application_use_case(
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
    application_repository: Annotated[ApplicationRepository, Depends(get_application_repository)],
) -> CreateApplicationUseCase:
    return CreateApplicationUseCase(
        job_posting_repo=job_posting_repository,
        application_repo=application_repository,
    )


def get_get_application_use_case(
    application_repository: Annotated[ApplicationRepository, Depends(get_application_repository)],
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
) -> GetApplicationUseCase:
    return GetApplicationUseCase(application_repository, job_posting_repository)


def get_list_candidate_applications_use_case(
    application_repository: Annotated[ApplicationRepository, Depends(get_application_repository)],
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
) -> ListCandidateApplicationsUseCase:
    return ListCandidateApplicationsUseCase(application_repository, job_posting_repository)


def get_job_posting_lifecycle_authorizer(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    business_account_repository: Annotated[
        BusinessAccountRepository,
        Depends(get_business_account_repository),
    ],
) -> JobPostingLifecycleAuthorizer:
    from app.infrastructure.job_search.job_posting_lifecycle_authorizer import (
        BusinessAccountJobPostingLifecycleAuthorizer,
    )

    return BusinessAccountJobPostingLifecycleAuthorizer(
        user_repository,
        business_account_repository,
    )


def get_search_jobs_use_case(
    scraper: Annotated[JobScraperGateway, Depends(get_job_scraper_gateway)],
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
) -> SearchJobsUseCase:
    return SearchJobsUseCase(
        scraper=scraper,
        job_posting_repo=job_posting_repository,
    )


def get_search_agent_repository(session: DbSession) -> SearchAgentRepository:
    return SQLAlchemySearchAgentRepository(session=session)


def get_create_search_agent_use_case(
    repo: Annotated[SearchAgentRepository, Depends(get_search_agent_repository)],
) -> CreateSearchAgentUseCase:
    return CreateSearchAgentUseCase(repo=repo)


def get_get_search_agent_use_case(
    repo: Annotated[SearchAgentRepository, Depends(get_search_agent_repository)],
) -> GetSearchAgentUseCase:
    return GetSearchAgentUseCase(repo=repo)


def get_update_search_agent_use_case(
    repo: Annotated[SearchAgentRepository, Depends(get_search_agent_repository)],
) -> UpdateSearchAgentUseCase:
    return UpdateSearchAgentUseCase(repo=repo)


def get_delete_search_agent_use_case(
    repo: Annotated[SearchAgentRepository, Depends(get_search_agent_repository)],
) -> DeleteSearchAgentUseCase:
    return DeleteSearchAgentUseCase(repo=repo)


def get_run_search_agent_use_case(
    repo: Annotated[SearchAgentRepository, Depends(get_search_agent_repository)],
    search_uc: Annotated[SearchJobsUseCase, Depends(get_search_jobs_use_case)],
) -> RunSearchAgentUseCase:
    return RunSearchAgentUseCase(agent_repo=repo, search_jobs_use_case=search_uc)


# ---------------------------------------------------------------------------
# Storage — factories
# ---------------------------------------------------------------------------
def get_upload_cv_use_case(
    profile_repo: Annotated[CandidateProfileRepository, Depends(get_candidate_profile_repository)],
    storage: Annotated[StorageGateway, Depends(get_storage_gateway)],
) -> UploadCVUseCase:
    return UploadCVUseCase(profile_repo=profile_repo, storage=storage)


def get_delete_cv_use_case(
    profile_repo: Annotated[CandidateProfileRepository, Depends(get_candidate_profile_repository)],
    storage: Annotated[StorageGateway, Depends(get_storage_gateway)],
) -> DeleteCVUseCase:
    return DeleteCVUseCase(profile_repo=profile_repo, storage=storage)


def get_download_cv_use_case(
    profile_repo: Annotated[CandidateProfileRepository, Depends(get_candidate_profile_repository)],
    storage: Annotated[StorageGateway, Depends(get_storage_gateway)],
) -> DownloadCVUseCase:
    return DownloadCVUseCase(profile_repo=profile_repo, storage=storage)


# ---------------------------------------------------------------------------
# LinkedIn OAuth — factories
# ---------------------------------------------------------------------------
def get_linkedin_oauth_adapter() -> LinkedInOAuthAdapter:
    return LinkedInOAuthAdapter(
        client_id=settings.LINKEDIN_CLIENT_ID,
        client_secret=settings.LINKEDIN_CLIENT_SECRET,
    )


def get_linkedin_oauth_use_case(
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
) -> LinkedInOAuthUseCase:
    return LinkedInOAuthUseCase(
        oauth_gateway=get_linkedin_oauth_adapter(),
        user_repo=user_repo,
        allowed_redirect_uris=settings.LINKEDIN_ALLOWED_REDIRECT_URIS,
    )


def get_linkedin_callback_use_case(
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
    freemium: Annotated[
        AssignFreemiumOnSignupUseCase,
        Depends(get_assign_freemium_on_signup_use_case),
    ],
    profile_repo: Annotated[CandidateProfileRepository, Depends(get_candidate_profile_repository)],
    refresh_token_repo: Annotated[RefreshTokenRepository, Depends(get_refresh_token_repository)],
) -> LinkedInCallbackUseCase:
    return LinkedInCallbackUseCase(
        oauth_gateway=get_linkedin_oauth_adapter(),
        user_repo=user_repo,
        token_service=JWTTokenServiceAdapter(),
        freemium_use_case=freemium,
        profile_repo=profile_repo,
        refresh_token_repo=refresh_token_repo,
        allowed_redirect_uris=settings.LINKEDIN_ALLOWED_REDIRECT_URIS,
    )


# ---------------------------------------------------------------------------
# AI Analysis — composition root
# ---------------------------------------------------------------------------
def get_model_router() -> ModelRouter:
    from app.infrastructure.ai.ollama_embedding_adapter import OllamaEmbeddingAdapter
    from app.infrastructure.ai.ollama_llm_gateway import OllamaLLMGateway

    config = ProviderConfig(
        embedding_provider=settings.EMBEDDING_PROVIDER,
        llm_provider=settings.LLM_PROVIDER,
        ollama_base_url=settings.OLLAMA_BASE_URL,
        ollama_embedding_model=settings.OLLAMA_EMBEDDING_MODEL,
        ollama_llm_model=settings.OLLAMA_LLM_MODEL,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    providers: dict[str, EmbeddingPort | LLMGatewayPort] = {
        "embedding_ollama": OllamaEmbeddingAdapter(
            base_url=config.ollama_base_url,
            model=config.ollama_embedding_model,
        ),
        "llm_ollama": OllamaLLMGateway(
            base_url=config.ollama_base_url,
            model=config.ollama_llm_model,
            timeout=settings.OLLAMA_TIMEOUT,
        ),
    }

    return ModelRouter(config=config, providers=providers)


def get_generate_embeddings_use_case(
    router: Annotated[ModelRouter, Depends(get_model_router)],
) -> GenerateEmbeddingsUseCase:
    return GenerateEmbeddingsUseCase(router=router)


def get_generate_llm_completion_use_case(
    router: Annotated[ModelRouter, Depends(get_model_router)],
) -> GenerateLLMCompletionUseCase:
    return GenerateLLMCompletionUseCase(router=router)


def get_analyze_job_description_use_case(
    router: Annotated[ModelRouter, Depends(get_model_router)],
) -> AnalyzeJobDescriptionUseCase:
    return AnalyzeJobDescriptionUseCase(router=router)


def get_ai_analysis_repository(session: DbSession) -> AIAnalysisRepository:
    return SQLAlchemyAIAnalysisRepository(session=session)


def get_vector_store(session: DbSession) -> VectorStorePort:
    from app.infrastructure.ai.timescale_vector_store import TimescaleVectorStoreAdapter

    return TimescaleVectorStoreAdapter(session=session)


def get_soft_delete_job_posting_use_case(
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
    authorizer: Annotated[
        JobPostingLifecycleAuthorizer,
        Depends(get_job_posting_lifecycle_authorizer),
    ],
    vector_store: Annotated[JobPostingEmbeddingInvalidator, Depends(get_vector_store)],
) -> SoftDeleteJobPostingUseCase:
    return SoftDeleteJobPostingUseCase(
        job_posting_repo=job_posting_repository,
        authorizer=authorizer,
        embedding_invalidator=vector_store,
    )


def get_restore_job_posting_use_case(
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
    authorizer: Annotated[
        JobPostingLifecycleAuthorizer,
        Depends(get_job_posting_lifecycle_authorizer),
    ],
) -> RestoreJobPostingUseCase:
    return RestoreJobPostingUseCase(job_posting_repo=job_posting_repository, authorizer=authorizer)


def get_get_job_posting_use_case(
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
    authorizer: Annotated[
        JobPostingLifecycleAuthorizer,
        Depends(get_job_posting_lifecycle_authorizer),
    ],
) -> GetJobPostingUseCase:
    return GetJobPostingUseCase(job_posting_repo=job_posting_repository, authorizer=authorizer)


def get_job_posting_index_authorizer(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    business_account_repository: Annotated[
        BusinessAccountRepository, Depends(get_business_account_repository)
    ],
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
) -> JobPostingIndexAuthorizer:
    return BusinessAccountJobPostingIndexAuthorizer(
        user_repository=user_repository,
        business_account_repository=business_account_repository,
        job_posting_repository=job_posting_repository,
    )


def get_embedding_port() -> EmbeddingPort:
    from app.infrastructure.ai.ollama_embedding_adapter import OllamaEmbeddingAdapter

    return OllamaEmbeddingAdapter(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_EMBEDDING_MODEL,
        timeout=settings.OLLAMA_TIMEOUT,
    )


def get_langgraph_pipeline(session: DbSession) -> AIAnalysisPipelinePort:
    from app.infrastructure.ai.langgraph_pipeline_adapter import LangGraphPipelineAdapter
    from app.infrastructure.ai.ollama_embedding_adapter import OllamaEmbeddingAdapter
    from app.infrastructure.ai.ollama_llm_gateway import OllamaLLMGateway

    llm = OllamaLLMGateway(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_LLM_MODEL,
        timeout=settings.OLLAMA_TIMEOUT,
    )
    embedding = OllamaEmbeddingAdapter(
        base_url=settings.OLLAMA_BASE_URL,
        model=settings.OLLAMA_EMBEDDING_MODEL,
        timeout=settings.OLLAMA_TIMEOUT,
    )
    return LangGraphPipelineAdapter(session=session, llm=llm, embedding_port=embedding)


def get_compute_match_score_use_case(
    repo: Annotated[AIAnalysisRepository, Depends(get_ai_analysis_repository)],
    pipeline: Annotated[AIAnalysisPipelinePort, Depends(get_langgraph_pipeline)],
) -> ComputeMatchScoreUseCase:
    return ComputeMatchScoreUseCase(repo=repo, pipeline=pipeline)


def get_get_analysis_use_case(
    repo: Annotated[AIAnalysisRepository, Depends(get_ai_analysis_repository)],
) -> GetAnalysisUseCase:
    return GetAnalysisUseCase(repo=repo)


def get_index_candidate_profile_use_case(
    profile_repo: Annotated[CandidateProfileRepository, Depends(get_candidate_profile_repository)],
    embedding: Annotated[EmbeddingPort, Depends(get_embedding_port)],
    vector_store: Annotated[VectorStorePort, Depends(get_vector_store)],
) -> IndexCandidateProfileUseCase:
    return IndexCandidateProfileUseCase(
        profile_repo=profile_repo,
        embedding=embedding,
        vector_store=vector_store,
    )


def get_index_job_posting_use_case(
    job_posting_repository: Annotated[JobPostingRepository, Depends(get_job_posting_repository)],
    authorizer: Annotated[JobPostingIndexAuthorizer, Depends(get_job_posting_index_authorizer)],
    embedding: Annotated[EmbeddingPort, Depends(get_embedding_port)],
    vector_store: Annotated[VectorStorePort, Depends(get_vector_store)],
) -> IndexJobPostingUseCase:
    return IndexJobPostingUseCase(
        job_posting_repo=job_posting_repository,
        authorizer=authorizer,
        embedding=embedding,
        vector_store=vector_store,
    )


def get_get_candidate_job_matches_use_case(
    vector_store: Annotated[VectorStorePort, Depends(get_vector_store)],
) -> GetCandidateJobMatchesUseCase:
    return GetCandidateJobMatchesUseCase(vector_store=vector_store)


# ---------------------------------------------------------------------------
# Annotated aliases - to be imported in the routes
# ---------------------------------------------------------------------------
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
CreateCandidateWithFreemiumDep = Annotated[
    CreateCandidateWithFreemiumUseCase,
    Depends(get_create_candidate_with_freemium_use_case),
]
UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]
RefreshTokenUseCaseDep = Annotated[RefreshTokenUseCase, Depends(get_refresh_token_use_case)]
LogoutUseCaseDep = Annotated[LogoutUseCase, Depends(get_logout_use_case)]
RegisterUseCaseDep = Annotated[RegisterUseCase, Depends(get_register_use_case)]
ForgotPasswordUseCaseDep = Annotated[ForgotPasswordUseCase, Depends(get_forgot_password_use_case)]
ResetPasswordUseCaseDep = Annotated[ResetPasswordUseCase, Depends(get_reset_password_use_case)]
SubscriptionRepositoryDep = Annotated[SubscriptionRepository, Depends(get_subscription_repository)]
CreateCheckoutDep = Annotated[
    CreateCheckoutSessionUseCase,
    Depends(get_create_checkout_session_use_case),
]
GetBillingHistoryDep = Annotated[
    GetBillingHistoryUseCase,
    Depends(get_billing_history_use_case),
]
GetBillingProfileDep = Annotated[
    GetBillingProfileUseCase,
    Depends(get_billing_profile_use_case),
]
HandleWebhookDep = Annotated[
    HandleStripeWebhookUseCase,
    Depends(get_handle_stripe_webhook_use_case),
]
SyncPricesDep = Annotated[SyncStripePricesUseCase, Depends(get_sync_stripe_prices_use_case)]
BillingGatewayDep = Annotated[BillingGateway, Depends(get_billing_gateway)]
AssignFreemiumDep = Annotated[
    AssignFreemiumOnSignupUseCase,
    Depends(get_assign_freemium_on_signup_use_case),
]
SearchJobsDep = Annotated[SearchJobsUseCase, Depends(get_search_jobs_use_case)]
CreateApplicationDep = Annotated[
    CreateApplicationUseCase,
    Depends(get_create_application_use_case),
]
GetApplicationDep = Annotated[GetApplicationUseCase, Depends(get_get_application_use_case)]
ListCandidateApplicationsDep = Annotated[
    ListCandidateApplicationsUseCase,
    Depends(get_list_candidate_applications_use_case),
]
SoftDeleteJobPostingDep = Annotated[
    SoftDeleteJobPostingUseCase,
    Depends(get_soft_delete_job_posting_use_case),
]
RestoreJobPostingDep = Annotated[
    RestoreJobPostingUseCase,
    Depends(get_restore_job_posting_use_case),
]
GetJobPostingDep = Annotated[
    GetJobPostingUseCase,
    Depends(get_get_job_posting_use_case),
]
CreateSearchAgentDep = Annotated[
    CreateSearchAgentUseCase,
    Depends(get_create_search_agent_use_case),
]
GetSearchAgentDep = Annotated[GetSearchAgentUseCase, Depends(get_get_search_agent_use_case)]
UpdateSearchAgentDep = Annotated[
    UpdateSearchAgentUseCase,
    Depends(get_update_search_agent_use_case),
]
DeleteSearchAgentDep = Annotated[
    DeleteSearchAgentUseCase,
    Depends(get_delete_search_agent_use_case),
]
RunSearchAgentDep = Annotated[RunSearchAgentUseCase, Depends(get_run_search_agent_use_case)]
LinkedInOAuthUseCaseDep = Annotated[LinkedInOAuthUseCase, Depends(get_linkedin_oauth_use_case)]
LinkedInCallbackUseCaseDep = Annotated[
    LinkedInCallbackUseCase,
    Depends(get_linkedin_callback_use_case),
]
GetCandidateProfileDep = Annotated[
    GetCandidateProfileUseCase,
    Depends(get_candidate_profile_use_case),
]
UpsertCandidateProfileDep = Annotated[
    UpsertCandidateProfileUseCase,
    Depends(get_upsert_candidate_profile_use_case),
]
UploadCVDep = Annotated[UploadCVUseCase, Depends(get_upload_cv_use_case)]
DeleteCVDep = Annotated[DeleteCVUseCase, Depends(get_delete_cv_use_case)]
DownloadCVDep = Annotated[DownloadCVUseCase, Depends(get_download_cv_use_case)]
ModelRouterDep = Annotated[ModelRouter, Depends(get_model_router)]
GenerateEmbeddingsDep = Annotated[
    GenerateEmbeddingsUseCase,
    Depends(get_generate_embeddings_use_case),
]
GenerateLLMCompletionDep = Annotated[
    GenerateLLMCompletionUseCase,
    Depends(get_generate_llm_completion_use_case),
]
AnalyzeJobDescriptionDep = Annotated[
    AnalyzeJobDescriptionUseCase,
    Depends(get_analyze_job_description_use_case),
]
ComputeMatchScoreDep = Annotated[
    ComputeMatchScoreUseCase,
    Depends(get_compute_match_score_use_case),
]
GetAnalysisDep = Annotated[GetAnalysisUseCase, Depends(get_get_analysis_use_case)]
IndexCandidateProfileDep = Annotated[
    IndexCandidateProfileUseCase,
    Depends(get_index_candidate_profile_use_case),
]
IndexJobPostingDep = Annotated[IndexJobPostingUseCase, Depends(get_index_job_posting_use_case)]
GetCandidateJobMatchesDep = Annotated[
    GetCandidateJobMatchesUseCase,
    Depends(get_get_candidate_job_matches_use_case),
]
