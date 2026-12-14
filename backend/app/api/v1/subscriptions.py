"""Free platform access and cancellation of historical recurring payments."""
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import CurrentUser, require_zzp
from app.core.database import get_db
from app.models.administration import AdministrationMember
from app.models.subscription import SubscriptionStatus
from app.models.user import User
from app.schemas.subscription import (
    CancelSubscriptionResponse, EntitlementResponse, SubscriptionMeResponse, SubscriptionResponse,
)
from app.services.subscription_service import subscription_service

router = APIRouter()
logger = logging.getLogger(__name__)
Database = Annotated[AsyncSession, Depends(get_db)]


async def _primary_membership(db: AsyncSession, user: User) -> AdministrationMember:
    member = await db.scalar(
        select(AdministrationMember)
        .where(AdministrationMember.user_id == user.id)
        .order_by(AdministrationMember.created_at, AdministrationMember.id)
        .limit(1)
    )
    if member is None:
        raise HTTPException(404, detail={"code": "NO_ADMINISTRATION", "message": "User has no administration"})
    return member


def _free_access() -> EntitlementResponse:
    return EntitlementResponse(
        status="ACTIVE", plan_code="free", is_paid=False, in_trial=False,
        can_use_pro_features=True, days_left_trial=0,
    )


@router.get("/me/subscription", response_model=SubscriptionResponse)
async def get_my_subscription(current_user: CurrentUser, db: Database):
    member = await _primary_membership(db, current_user)
    return SubscriptionResponse(
        administration_id=member.administration_id,
        cancel_at_period_end=False,
        **_free_access().model_dump(),
    )


@router.get("/me/subscription/entitlements", response_model=EntitlementResponse)
async def get_entitlements(current_user: CurrentUser, db: Database):
    await _primary_membership(db, current_user)
    return _free_access()


@router.get("/subscription/me", response_model=SubscriptionMeResponse)
async def get_subscription_me(current_user: CurrentUser, db: Database):
    member = await _primary_membership(db, current_user)
    legacy = await subscription_service.get_subscription(db, member.administration_id)
    return SubscriptionMeResponse(
        status="active", planCode="free", planName="Gratis toegang", daysRemaining=0,
        hasRecurringBilling=bool(
            legacy and legacy.provider_subscription_id and not legacy.cancel_at_period_end
            and legacy.status != SubscriptionStatus.CANCELED
        ),
    )


@router.post("/me/subscription/start-trial", status_code=410)
@router.post("/me/subscription/activate", status_code=410)
@router.post("/me/subscription/reactivate", status_code=410)
async def retired_billing_action(current_user: CurrentUser):
    require_zzp(current_user)
    raise HTTPException(410, detail={"code": "PLATFORM_FREE", "message": "ZZPers Hub is volledig gratis."})


@router.post("/me/subscription/cancel", response_model=CancelSubscriptionResponse)
async def cancel_subscription(
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Cancel Mollie subscription at period end.
    
    The subscription will remain active until the end of the current billing period.
    
    Returns:
        CancelSubscriptionResponse with cancellation status and message_nl
    """
    from app.services.mollie_subscription_service import mollie_subscription_service
    from app.integrations.mollie.client import MollieError

    require_zzp(current_user)

    member = await _primary_membership(db, current_user)

    try:
        result = await mollie_subscription_service.cancel_subscription(
            db=db,
            user=current_user,
            administration_id=member.administration_id,
        )
        
        return CancelSubscriptionResponse(**result)
    
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_REQUEST", "message": str(e)}
        )
    except MollieError as e:
        logger.error(f"Mollie error canceling subscription: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "code": "MOLLIE_ERROR",
                "message": f"Failed to cancel subscription: {str(e)}"
            }
        )
    except Exception as e:
        logger.exception(f"Error canceling subscription: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "code": "CANCELLATION_ERROR",
                "message": "Failed to cancel subscription"
            }
        )
