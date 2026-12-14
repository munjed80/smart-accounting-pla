"""Historical subscription records used when processing legacy Mollie payments."""
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from dateutil.relativedelta import relativedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.subscription import Plan, Subscription, SubscriptionStatus

logger = logging.getLogger(__name__)


class SubscriptionService:
    """Service for managing subscriptions and computing entitlements"""
    
    ZZP_FREE_PLAN_CODE = "free"
    
    async def ensure_trial_started(
        self,
        db: AsyncSession,
        administration_id: UUID,
    ) -> Subscription:
        """
        Ensure a trial subscription exists for the administration.
        Idempotent - returns existing subscription if already started.
        
        Args:
            db: Database session
            administration_id: Administration UUID
            
        Returns:
            Subscription: The trial subscription (new or existing)
        """
        # Check if subscription already exists
        result = await db.execute(
            select(Subscription)
            .where(Subscription.administration_id == administration_id)
            .order_by(Subscription.created_at.desc())
        )
        existing_subscription = result.scalars().first()
        
        if existing_subscription:
            logger.info(
                f"Subscription already exists for administration {administration_id}: "
                f"status={existing_subscription.status}"
            )
            return existing_subscription
        
        # Get the configured free trial plan
        plan_result = await db.execute(
            select(Plan).where(Plan.code == self.ZZP_FREE_PLAN_CODE)
        )
        plan = plan_result.scalar_one_or_none()
        
        if not plan:
            raise ValueError(f"Plan with code '{self.ZZP_FREE_PLAN_CODE}' not found")
        
        # Create new trial subscription
        now = datetime.now(timezone.utc)
        # The public offer is three calendar months, even if the plan row predates it.
        trial_end = now + relativedelta(months=3)
        override_days = settings.billing_trial_override_days
        if override_days is not None:
            trial_end = min(trial_end, now + timedelta(days=override_days))

        subscription = Subscription(
            administration_id=administration_id,
            plan_id=plan.id,
            plan_code=plan.code,
            status=SubscriptionStatus.TRIALING,
            trial_start_at=now,
            trial_end_at=trial_end,
            starts_at=now,  # Legacy field - kept for backward compatibility with old admin tools
            ends_at=None,
            cancel_at_period_end=False,
        )
        
        db.add(subscription)
        await db.commit()
        await db.refresh(subscription)
        
        logger.info(
            f"Created trial subscription for administration {administration_id}: "
            f"trial ends at {trial_end}"
        )
        
        return subscription
    
    async def get_subscription(
        self,
        db: AsyncSession,
        administration_id: UUID,
    ) -> Optional[Subscription]:
        """
        Get the current subscription for an administration.
        
        Args:
            db: Database session
            administration_id: Administration UUID
            
        Returns:
            Optional[Subscription]: The current subscription or None
        """
        result = await db.execute(
            select(Subscription)
            .where(Subscription.administration_id == administration_id)
            .order_by(Subscription.created_at.desc())
        )
        return result.scalars().first()
    
# Singleton instance
subscription_service = SubscriptionService()
