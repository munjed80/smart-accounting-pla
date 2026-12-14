"""Access is independent of historical billing records and deployment flags."""
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.subscription import Subscription, SubscriptionStatus


@pytest.mark.asyncio
@pytest.mark.parametrize("legacy_status", [None, *SubscriptionStatus])
async def test_free_access_for_new_and_existing_accounts(
    async_client, test_administration, test_zzp_plan, auth_headers, db_session, legacy_status
):
    if legacy_status is not None:
        db_session.add(Subscription(
            administration_id=test_administration.id, plan_id=test_zzp_plan.id,
            plan_code="starter", status=legacy_status, starts_at=datetime.now(timezone.utc), provider_subscription_id="sub_existing",
        ))
        await db_session.commit()

    with patch.object(settings, "BILLING_FORCE_PAYWALL", True):
        for path in ["/me/subscription", "/me/subscription/entitlements"]:
            response = await async_client.get("/api/v1" + path, headers=auth_headers)
            assert response.status_code == 200
            data = response.json()
            assert data["plan_code"] == "free"
            assert data["can_use_pro_features"]
            assert not any(data[key] for key in ["is_paid", "in_trial", "force_paywall"])

        for path in ["/zzp/integrations", "/zzp/dashboard", "/zzp/integrations/entitlements"]:
            response = await async_client.get("/api/v1" + path, headers=auth_headers)
            assert response.status_code == 200, response.text
        assert response.json()["can_use_integrations"]

    summary = await async_client.get("/api/v1/subscription/me", headers=auth_headers)
    assert summary.json()["endDate"] is None
    assert summary.json()["hasRecurringBilling"] == (legacy_status not in [None, SubscriptionStatus.CANCELED])
    records = (await db_session.scalars(select(Subscription))).all()
    assert [row.status for row in records] == ([legacy_status] if legacy_status else [])


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["activate", "reactivate", "start-trial"])
async def test_retired_actions_cannot_create_charges(async_client, auth_headers, action):
    with patch("app.services.mollie_subscription_service.MollieClient") as provider:
        response = await async_client.post("/api/v1/me/subscription/" + action, headers=auth_headers)
        assert response.status_code == 410
        assert response.json()["detail"]["code"] == "PLATFORM_FREE"
        provider.assert_not_called()


@pytest.mark.asyncio
async def test_free_access_still_requires_login(async_client):
    response = await async_client.get("/api/v1/zzp/integrations")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_my_subscription_no_administration(async_client, test_user, test_administration, test_zzp_plan, auth_headers, db_session):
    """Test GET /api/v1/me/subscription returns 404 if user has no administration"""
    from sqlalchemy import text, delete
    from app.models.administration import AdministrationMember
    
    # Remove the administration membership that was created by the fixture
    await db_session.execute(
        delete(AdministrationMember).where(AdministrationMember.user_id == test_user.id)
    )
    await db_session.commit()
    
    response = await async_client.get(
        "/api/v1/me/subscription",
        headers=auth_headers,
    )
    
    # Assertions
    assert response.status_code == 404
    data = response.json()
    assert data["detail"]["code"] == "NO_ADMINISTRATION"
