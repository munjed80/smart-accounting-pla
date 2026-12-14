"""
Tests for subscription service and entitlement logic.

Tests the subscription state machine, trial handling, and entitlement computation.
"""
import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from dateutil.relativedelta import relativedelta
from sqlalchemy import select

from app.services.subscription_service import subscription_service
from app.models.subscription import Plan, Subscription, SubscriptionStatus
from app.models.administration import Administration, AdministrationMember, MemberRole
from app.models.user import User


@pytest.mark.asyncio
async def test_ensure_trial_started_creates_new_subscription(db_session):
    """Test that ensure_trial_started creates a new trial subscription"""
    # Create test user and administration
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        full_name="Test User",
        role="zzp",
        is_active=True,
    )
    db_session.add(user)
    
    admin = Administration(
        name="Test Admin",
        description="Test",
    )
    db_session.add(admin)
    await db_session.commit()
    
    # Create Free plan
    plan = Plan(
        code="free",
        name="Free",
        price_monthly=0.00,
        trial_days=90,
        max_invoices=999999,
        max_storage_mb=5120,
        max_users=1,
    )
    db_session.add(plan)
    await db_session.commit()
    
    # Ensure trial started
    subscription = await subscription_service.ensure_trial_started(db_session, admin.id)
    
    # Assertions
    assert subscription is not None
    assert subscription.administration_id == admin.id
    assert subscription.plan_code == "free"
    assert subscription.status == SubscriptionStatus.TRIALING
    assert subscription.trial_start_at is not None
    assert subscription.trial_end_at is not None
    assert subscription.cancel_at_period_end is False
    
    assert subscription.trial_end_at == subscription.trial_start_at + relativedelta(months=3)


@pytest.mark.asyncio
async def test_ensure_trial_started_is_idempotent(db_session):
    """Test that ensure_trial_started is idempotent and returns existing subscription"""
    # Create test administration and plan
    admin = Administration(name="Test Admin", description="Test")
    db_session.add(admin)
    
    plan = Plan(
        code="free",
        name="Free",
        price_monthly=0.00,
        trial_days=30,
        max_invoices=999999,
        max_storage_mb=5120,
        max_users=1,
    )
    db_session.add(plan)
    await db_session.commit()
    
    # First call - creates subscription
    subscription1 = await subscription_service.ensure_trial_started(db_session, admin.id)
    sub1_id = subscription1.id
    
    # Second call - should return same subscription
    subscription2 = await subscription_service.ensure_trial_started(db_session, admin.id)
    
    # Assertions
    assert subscription1.id == subscription2.id
    assert subscription2.id == sub1_id


@pytest.mark.asyncio
async def test_get_subscription(db_session):
    """Test getting subscription by administration ID"""
    # Create administration and plan
    admin = Administration(name="Test Admin", description="Test")
    db_session.add(admin)
    
    plan = Plan(
        code="free",
        name="Free",
        price_monthly=0.00,
        trial_days=30,
        max_invoices=999999,
        max_storage_mb=5120,
        max_users=1,
    )
    db_session.add(plan)
    await db_session.commit()
    
    # Create subscription
    now = datetime.now(timezone.utc)
    subscription = Subscription(
        administration_id=admin.id,
        plan_id=plan.id,
        plan_code=plan.code,
        status=SubscriptionStatus.TRIALING,
        trial_start_at=now,
        trial_end_at=now + timedelta(days=30),
        starts_at=now,
        cancel_at_period_end=False,
    )
    db_session.add(subscription)
    await db_session.commit()
    
    # Get subscription
    retrieved_subscription = await subscription_service.get_subscription(db_session, admin.id)
    
    # Assertions
    assert retrieved_subscription is not None
    assert retrieved_subscription.id == subscription.id
    assert retrieved_subscription.administration_id == admin.id


@pytest.mark.asyncio
async def test_get_subscription_returns_none_if_not_exists(db_session):
    """Test get_subscription returns None if no subscription exists"""
    # Create administration without subscription
    admin = Administration(name="Test Admin", description="Test")
    db_session.add(admin)
    await db_session.commit()
    
    # Get subscription
    retrieved_subscription = await subscription_service.get_subscription(db_session, admin.id)
    
    # Assertions
    assert retrieved_subscription is None
