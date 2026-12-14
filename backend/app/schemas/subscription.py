"""Pydantic schemas for subscription API"""
from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field


class SubscriptionResponse(BaseModel):
    """Response schema for subscription information"""
    id: Optional[UUID] = None
    administration_id: UUID
    plan_code: str
    status: str
    trial_start_at: Optional[datetime] = None
    trial_end_at: Optional[datetime] = None
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    # Provider fields (Mollie integration)
    provider: Optional[str] = None
    provider_subscription_id: Optional[str] = None
    scheduled: bool = Field(default=False, description="Whether subscription is scheduled to start after trial")
    next_payment_date: Optional[datetime] = Field(None, description="Next payment date (best effort)")
    
    # Entitlement flags
    is_paid: bool = Field(description="Whether subscription is paid (ACTIVE status)")
    in_trial: bool = Field(description="Whether subscription is in trial period")
    can_use_pro_features: bool = Field(description="Whether user can access pro features")
    days_left_trial: int = Field(description="Days remaining in trial (0 if not in trial)")
    force_paywall: bool = Field(
        default=False,
        description="Whether force-paywall test mode is active (BILLING_FORCE_PAYWALL=true)",
    )
    
    class Config:
        from_attributes = True


class EntitlementResponse(BaseModel):
    """Response schema for entitlement check"""
    is_paid: bool = Field(description="Whether subscription is paid (ACTIVE status)")
    in_trial: bool = Field(description="Whether subscription is in trial period")
    can_use_pro_features: bool = Field(description="Whether user can access pro features")
    days_left_trial: int = Field(description="Days remaining in trial (0 if not in trial)")
    status: str = Field(description="Subscription status (TRIALING, ACTIVE, EXPIRED, etc.)")
    plan_code: Optional[str] = Field(None, description="Plan code (e.g., 'zzp_basic')")
    force_paywall: bool = Field(
        default=False,
        description="Whether force-paywall test mode is active (BILLING_FORCE_PAYWALL=true)",
    )


class StartTrialRequest(BaseModel):
    """Request schema for starting a trial"""
    pass  # Idempotent, no parameters needed


class StartTrialResponse(BaseModel):
    """Response schema for starting a trial"""
    subscription_id: UUID
    status: str
    trial_start_at: datetime
    trial_end_at: datetime
    message: str = Field(description="Success message in Dutch")


class ActivateSubscriptionRequest(BaseModel):
    """Request schema for activating a subscription"""
    plan_code: Optional[str] = Field(
        'zzp_1m',
        description="Prepaid access: zzp_1m (€6), zzp_3m (€14), zzp_6m (€25), zzp_12m (€39).",
    )


class ActivateSubscriptionResponse(BaseModel):
    """Response schema for activating a subscription"""
    status: str = Field(description="Subscription status (TRIALING, ACTIVE, etc.)")
    in_trial: bool = Field(description="Whether still in trial period")
    trial_end_at: Optional[str] = Field(None, description="Trial end date (ISO format)")
    scheduled: bool = Field(description="Whether subscription is scheduled to start after trial")
    provider_subscription_id: Optional[str] = Field(None, description="Mollie subscription ID")
    checkout_url: Optional[str] = Field(None, description="Mollie checkout URL – redirect the browser here for immediate payment")
    message_nl: Optional[str] = Field(None, description="Dutch message describing the subscription state")


class CancelSubscriptionResponse(BaseModel):
    """Response schema for canceling a subscription"""
    subscription: dict = Field(description="Updated subscription data")
    message_nl: Optional[str] = Field(None, description="Dutch message describing the cancellation")


class ReactivateSubscriptionResponse(BaseModel):
    """Response schema for reactivating a subscription"""
    subscription: dict = Field(description="Updated subscription data")
    message_nl: Optional[str] = Field(None, description="Dutch message describing the reactivation")


class SubscriptionMeResponse(BaseModel):
    """Simplified subscription response for ZZP settings page (GET /subscription/me)"""
    status: str = Field(description="Simplified status: trial | active | expired")
    hasRecurringBilling: bool = False
    planCode: Optional[str] = Field(None, description="Current plan code (e.g. free, starter, zzp_pro)")
    planName: Optional[str] = Field(None, description="Human-readable Dutch plan name")
    startDate: Optional[str] = Field(None, description="Subscription start date (ISO 8601)")
    endDate: Optional[str] = Field(None, description="Subscription end date (ISO 8601)")
    daysRemaining: int = Field(description="Days remaining until subscription ends (0 if expired)")
