from datetime import UTC, datetime
import logging
from uuid import UUID

from app.application.billing.dto import (
    BillingAccountOverviewResult,
    BillingHistoryResult,
    CheckoutSessionResult,
)
from app.application.billing.ports import (
    BillingGateway,
    BillingPriceRepository,
    BillingProfileRepository,
    InvoiceRepository,
    SubscriptionRepository,
)
from app.application.common.ports import TransactionManager
from app.application.users.ports import UserRepository
from app.domain.billing.entities.billing_price import BillingPrice
from app.domain.billing.entities.billing_profile import BillingProfile
from app.domain.billing.entities.subscription import Subscription
from app.domain.billing.enums import Plan, SubscriptionStatus
from app.domain.billing.services import map_stripe_subscription_status
from app.domain.common.exceptions import BadRequestError, NotFoundError

logger = logging.getLogger(__name__)


def _stripe_timestamp_to_datetime(value: object) -> datetime | None:
    if value is None:
        return None

    try:
        return datetime.fromtimestamp(int(value), tz=UTC)
    except (TypeError, ValueError, OSError):
        logger.debug("Invalid Stripe timestamp ignored: %s", value)
        return None


def _extract_subscription_summary_fields(obj: dict) -> dict[str, object | None]:
    items = obj.get("items", {}).get("data", [])
    first_item = items[0] if items else {}
    price = first_item.get("price", {}) if isinstance(first_item, dict) else {}

    amount = obj.get("amount")
    if amount is None:
        amount = price.get("unit_amount")

    currency = obj.get("currency")
    if currency is None:
        currency = price.get("currency")

    return {
        "current_period_start": _stripe_timestamp_to_datetime(obj.get("current_period_start")),
        "current_period_end": _stripe_timestamp_to_datetime(obj.get("current_period_end")),
        "cancel_at_period_end": obj.get("cancel_at_period_end"),
        "canceled_at": _stripe_timestamp_to_datetime(obj.get("canceled_at")),
        "amount": int(amount) if amount is not None else None,
        "currency": currency,
    }


class AssignFreemiumOnSignupUseCase:
    """
    Use case for assigning a freemium subscription to a user on signup.
    If the user already has a subscription, it is returned instead of creating a new one.
    - Create Stripe customer
    - Create Stripe Freemium subscription
    - Create local subscription linked to BillingPrice
    """

    def __init__(
        self,
        subscription_repository: SubscriptionRepository,
        user_repository: UserRepository,
        billing_price_repository: BillingPriceRepository,
        billing_gateway: BillingGateway,
        transaction_manager: TransactionManager,
    ):
        self.subscription_repository = subscription_repository
        self.user_repository = user_repository
        self.billing_price_repository = billing_price_repository
        self.billing_gateway = billing_gateway
        self.transaction_manager = transaction_manager

    async def execute(self, user_id: UUID) -> Subscription:
        existing = await self.subscription_repository.get_by_user_id(user_id)
        if existing:
            return existing

        user = await self.user_repository.get_by_id(user_id)
        if not user:
            logger.error("User not found for ID: %s. Cannot assign freemium subscription.", user_id)
            raise NotFoundError(
                code="user_not_found",
                details=f"User not found: {user_id}",
            )

        freemium_price = await self.billing_price_repository.get_active_by_plan(Plan.FREEMIUM)
        if not freemium_price:
            logger.error(
                "Freemium price not found in database. Cannot assign freemium subscription."
            )
            raise NotFoundError(
                code="freemium_price_not_found",
                details="Freemium price not configured. Please contact support.",
            )

        await self.transaction_manager.commit()

        stripe_customer_id = await self.billing_gateway.create_customer(
            email=str(user.email), user_id=user.id
        )

        # Update user with Stripe customer ID
        await self.user_repository.update_stripe_customer_id(user.id, stripe_customer_id)

        stripe_subscription_id = await self.billing_gateway.create_subscription(
            customer_id=stripe_customer_id,
            stripe_price_id=freemium_price.stripe_price_id,
            user_id=user.id,
            plan=Plan.FREEMIUM,
        )

        subscription = Subscription.create_freemium(
            user_id=user.id,
            stripe_customer_id=stripe_customer_id,
            stripe_subscription_id=stripe_subscription_id,
            billing_price_id=freemium_price.id,
        )

        return await self.subscription_repository.create(subscription)


class CreateCheckoutSessionUseCase:
    """
    Create a checkout session for a user to upgrade to a paid plan.
    """

    def __init__(
        self,
        user_repository: UserRepository,
        billing_gateway: BillingGateway,
        subscription_repository: SubscriptionRepository,
    ) -> None:
        self.user_repository = user_repository
        self.billing_gateway = billing_gateway
        self.subscription_repository = subscription_repository

    async def execute(
        self,
        user_id: UUID,
        target_plan: str,
        success_url: str,
        cancel_url: str,
        idempotency_key: str | None = None,
    ) -> CheckoutSessionResult:
        """
        Create checkout session.
        :param user_id: User ID.
        :param target_plan: Target plan.
        :param success_url: Success URL.
        :param cancel_url: Cancel URL.
        :return: CheckoutSessionResult.
        """
        if target_plan == Plan.FREEMIUM.value:
            logger.info("Target plan is freemium. Cannot create checkout session.")
            raise BadRequestError(
                code="freemium_checkout_forbidden",
                details="Cannot create checkout session for freemium plan.",
            )

        try:
            plan = Plan(target_plan)
        except ValueError as exc:
            logger.error(exc)
            raise BadRequestError(
                code="invalid_subscription_plan",
                details=f"Invalid subscription plan: '{target_plan}.'",
            ) from exc

        if plan != Plan.PRO:
            raise BadRequestError(
                code="pro_checkout_only",
                details="Only the Pro plan is available through this checkout flow.",
            )

        # Fetch the user email for Stripe and verify the user exists before checkout creation.
        user = await self.user_repository.get_by_id(user_id)
        if not user:
            logger.error("User not found for ID: %s. Cannot create checkout session.", user_id)
            raise NotFoundError(
                code="user_not_found",
                details=f"User not found: {user_id}",
            )

        current_subscription = await self.subscription_repository.get_by_user_id(user_id)
        if current_subscription is None:
            raise BadRequestError(
                code="subscription_required",
                details="An active Freemium subscription is required before upgrading to Pro.",
            )
        if current_subscription.plan != Plan.FREEMIUM:
            raise BadRequestError(
                code="upgrade_not_allowed",
                details="Only a Candidate on Freemium can start the Pro upgrade flow.",
            )
        if current_subscription.status != SubscriptionStatus.ACTIVE:
            raise BadRequestError(
                code="subscription_not_ready",
                details="The current Subscription is not ready for a Pro upgrade.",
            )

        checkout_url = await self.billing_gateway.create_checkout_session(
            email=str(user.email),
            user_id=user.id,
            plan=plan.value,
            success_url=success_url,
            cancel_url=cancel_url,
            idempotency_key=idempotency_key,
        )

        return CheckoutSessionResult(checkout_url=checkout_url)


class SyncStripePricesUseCase:
    """
    Synchronize Stripe prices into database.
    Stripe Product or Price metadata must contain:
    plan=freemium
    plan=pro
    plan=enterprise
    """

    def __init__(
        self,
        billing_gateway: BillingGateway,
        billing_price_repository: BillingPriceRepository,
    ) -> None:
        self.billing_gateway = billing_gateway
        self.billing_price_repository = billing_price_repository

    async def execute(self) -> int:
        raw_prices = await self.billing_gateway.list_prices()
        synced_count = 0
        for raw_price in raw_prices:
            plan_raw = raw_price.get("plan")

            try:
                plan = Plan(plan_raw)
            except ValueError:
                logger.warning(
                    "Skipping Stripe price with invalid or missing plan metadata: %s",
                    raw_price.get("stripe_price_id"),
                )
                continue

            price = BillingPrice.create(
                plan=plan,
                stripe_price_id=raw_price["stripe_price_id"],
                stripe_product_id=raw_price["stripe_product_id"],
                currency=raw_price["currency"],
                amount=raw_price["amount"],
                interval=raw_price["interval"],
                active=raw_price["active"],
            )

            await self.billing_price_repository.upsert(price)
            synced_count += 1

        return synced_count


class GetBillingHistoryUseCase:
    """
    Retrieve the authenticated user's Stripe billing history with pagination metadata.
    """

    def __init__(
        self,
        user_repository: UserRepository,
        invoice_repository: InvoiceRepository,
    ) -> None:
        self.user_repository = user_repository
        self.invoice_repository = invoice_repository

    async def execute(
        self,
        user_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> BillingHistoryResult:
        user = await self.user_repository.get_by_id(user_id)
        if not user:
            raise NotFoundError(code="user_not_found", details=f"User not found: {user_id}")

        if not user.stripe_customer_id:
            return BillingHistoryResult(
                items=[],
                total=0,
                limit=limit,
                offset=offset,
                has_more=False,
            )

        total = await self.invoice_repository.count_by_stripe_customer_id(user.stripe_customer_id)
        if total == 0:
            return BillingHistoryResult(
                items=[],
                total=0,
                limit=limit,
                offset=offset,
                has_more=False,
            )

        items = list(
            await self.invoice_repository.get_by_stripe_customer_id(
                user.stripe_customer_id,
                limit=limit,
                offset=offset,
            )
        )
        has_more = (offset + len(items)) < total

        return BillingHistoryResult(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=has_more,
        )


class GetBillingProfileUseCase:
    """
    Retrieve the authenticated user's billing profile snapshot.
    """

    def __init__(self, billing_profile_repository: BillingProfileRepository) -> None:
        self.billing_profile_repository = billing_profile_repository

    async def execute(self, user_id: UUID) -> BillingProfile | None:
        return await self.billing_profile_repository.get_by_user_id(user_id)


class GetBillingAccountOverviewUseCase:
    """
    Retrieve the billing area read model for the authenticated user.
    """

    def __init__(
        self,
        user_repository: UserRepository,
        subscription_repository: SubscriptionRepository,
        billing_profile_repository: BillingProfileRepository,
        invoice_repository: InvoiceRepository,
    ) -> None:
        self.user_repository = user_repository
        self.subscription_repository = subscription_repository
        self.billing_profile_repository = billing_profile_repository
        self.invoice_repository = invoice_repository

    async def execute(
        self,
        user_id: UUID,
        history_limit: int = 3,
        history_offset: int = 0,
    ) -> BillingAccountOverviewResult:
        user = await self.user_repository.get_by_id(user_id)
        if not user:
            raise NotFoundError(code="user_not_found", details=f"User not found: {user_id}")

        subscription = await self.subscription_repository.get_by_user_id(user_id)
        if not subscription:
            raise NotFoundError(
                code="subscription_not_found",
                details=f"Subscription not found for user: {user_id}",
            )

        billing_profile = await self.billing_profile_repository.get_by_user_id(user_id)

        if not user.stripe_customer_id:
            billing_history = BillingHistoryResult(
                items=[],
                total=0,
                limit=history_limit,
                offset=history_offset,
                has_more=False,
            )
            return BillingAccountOverviewResult(
                subscription=subscription,
                billing_profile=billing_profile,
                billing_history=billing_history,
            )

        total = await self.invoice_repository.count_by_stripe_customer_id(user.stripe_customer_id)
        if total == 0:
            billing_history = BillingHistoryResult(
                items=[],
                total=0,
                limit=history_limit,
                offset=history_offset,
                has_more=False,
            )
        else:
            items = list(
                await self.invoice_repository.get_by_stripe_customer_id(
                    user.stripe_customer_id,
                    limit=history_limit,
                    offset=history_offset,
                )
            )
            billing_history = BillingHistoryResult(
                items=items,
                total=total,
                limit=history_limit,
                offset=history_offset,
                has_more=(history_offset + len(items)) < total,
            )

        return BillingAccountOverviewResult(
            subscription=subscription,
            billing_profile=billing_profile,
            billing_history=billing_history,
        )


class HandleStripeWebhookUseCase:
    """
    Handle Stripe webhook requests.
    Managed events:
    - checkout.session.completed      → assign_paid_plan (PENDING)
    - customer.subscription.created   → update_status depuis Stripe
    - customer.subscription.updated   → update_status depuis Stripe
    - customer.subscription.deleted   → CANCELED
    """

    def __init__(self, subscription_repository: SubscriptionRepository):
        self.subscription_repository = subscription_repository

    async def execute(self, event: dict) -> None:
        event_type = event.get("type")
        obj = event.get("data", {}).get("object", {})

        logger.info(f"Handling Stripe webhook event: type={event_type} object_id={obj.get('id')}")

        if event_type == "checkout.session.completed":
            await self._handle_checkout_session_completed(obj)

        elif event_type in {"customer.subscription.created", "customer.subscription.updated"}:
            await self._handle_subscription_update(obj)

        elif event_type == "customer.subscription.deleted":
            await self._handle_subscription_deleted(obj)
        else:
            logger.debug("Stripe webhook event ignored: type=%s", event_type)

    # -------------------------------------------------------------------------
    # Private handlers
    # -------------------------------------------------------------------------
    async def _handle_checkout_session_completed(self, obj: dict) -> None:
        """Handle checkout completion and persist the paid subscription summary when available."""
        metadata = obj.get("metadata", {})
        user_id_raw = metadata.get("user_id")
        plan_raw = metadata.get("plan")

        if not user_id_raw or not plan_raw:
            logger.warning(
                "checkout.session.completed: missing metadata: user_id=%s, plan=%s",
                user_id_raw,
                plan_raw,
            )
            return

        user_id = UUID(user_id_raw)
        try:
            plan = Plan(plan_raw)
        except ValueError:
            logger.error("checkout.session.completed: invalid plan in metadata: %s", plan_raw)
            return

        subscription = await self.subscription_repository.get_by_user_id(user_id)
        if not subscription:
            subscription = Subscription.create_freemium(user_id=user_id)
            subscription.assign_paid_plan(
                plan=plan,
                stripe_customer_id=obj.get("customer"),
                stripe_subscription_id=obj.get("subscription"),
                status=SubscriptionStatus.PENDING,
                **_extract_subscription_summary_fields(obj),
            )
            await self.subscription_repository.create(subscription)
            logger.info("Subscription created for user_id=%s, plan=%s", user_id, plan)
        else:
            subscription.assign_paid_plan(
                plan=plan,
                stripe_customer_id=obj.get("customer"),
                stripe_subscription_id=obj.get("subscription"),
                status=SubscriptionStatus.PENDING,
                **_extract_subscription_summary_fields(obj),
            )
            await self.subscription_repository.update(subscription)
            logger.info("Subscription updated for user_id=%s, plan=%s", user_id, plan)

    async def _handle_subscription_update(self, obj: dict) -> None:
        """Handle Stripe subscription changes and persist the latest status and summary fields."""
        stripe_subscription_id = obj.get("id")
        if not stripe_subscription_id:
            return

        subscription = await self.subscription_repository.get_by_stripe_subscription_id(
            stripe_subscription_id
        )
        if not subscription:
            logger.warning(
                "Subscription update received for unknown subscription: stripe_subscription_id=%s",
                stripe_subscription_id,
            )
            return

        stripe_status = obj.get("status", "incomplete")
        new_status = map_stripe_subscription_status(stripe_status)
        subscription.update_status(new_status)
        summary_fields = _extract_subscription_summary_fields(obj)
        subscription.current_period_start = summary_fields["current_period_start"]
        subscription.current_period_end = summary_fields["current_period_end"]
        subscription.cancel_at_period_end = summary_fields["cancel_at_period_end"]
        subscription.canceled_at = summary_fields["canceled_at"]
        subscription.amount = summary_fields["amount"]
        subscription.currency = summary_fields["currency"]
        await self.subscription_repository.update(subscription)
        logger.info(
            "Subscription status updated: stripe_subscription_id=%s, new_status=%s",
            stripe_subscription_id,
            new_status,
        )

    async def _handle_subscription_deleted(self, obj: dict) -> None:
        """Handle Stripe subscription deletion and mark the local subscription canceled."""
        stripe_subscription_id = obj.get("id")
        if not stripe_subscription_id:
            return

        subscription = await self.subscription_repository.get_by_stripe_subscription_id(
            stripe_subscription_id
        )
        if not subscription:
            logger.warning(
                "Subscription deletion received for unknown subscription: "
                "stripe_subscription_id=%s",
                stripe_subscription_id,
            )
            return

        subscription.update_status(SubscriptionStatus.CANCELED)
        await self.subscription_repository.update(subscription)
        logger.info(
            "Subscription canceled: stripe_subscription_id=%s, user_id=%s",
            stripe_subscription_id,
            subscription.user_id,
        )
