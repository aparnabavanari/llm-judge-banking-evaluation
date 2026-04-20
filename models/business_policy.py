"""
Pydantic models for business policies
"""
from pydantic import BaseModel, Field, field_validator
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum
import json


class PolicyType(str, Enum):
    """Type of business policy"""
    RISK_THRESHOLD = "risk_threshold"
    SCORING_RULE = "scoring_rule"
    VALIDATION_RULE = "validation_rule"
    ESCALATION_RULE = "escalation_rule"


class PolicyConfig(BaseModel):
    """Flexible policy configuration (JSON-based)"""
    # Base fields common to all policies
    enabled: bool = Field(default=True, description="Whether policy is active")
    
    # Risk threshold specific
    keywords: Optional[List[str]] = Field(default=None, description="Keywords for detection")
    weight_multiplier: Optional[float] = Field(default=1.0, ge=0.1, le=10.0)
    
    # Scoring rule specific
    min_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    max_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    adjustment_factor: Optional[float] = Field(default=None)
    
    # Validation rule specific
    required_fields: Optional[List[str]] = Field(default=None)
    regex_pattern: Optional[str] = Field(default=None)
    
    # Escalation rule specific
    amount_threshold: Optional[float] = Field(default=None, ge=0)
    auto_escalate: Optional[bool] = Field(default=False)
    notify_senior_review: Optional[bool] = Field(default=False)
    
    # Additional custom fields
    custom_fields: Optional[Dict[str, Any]] = Field(default=None)
    
    class Config:
        extra = "allow"  # Allow additional fields for flexibility


class BusinessPolicyBase(BaseModel):
    """Base business policy model"""
    policy_name: str = Field(..., min_length=1, max_length=100, description="Unique policy name")
    policy_type: PolicyType = Field(..., description="Type of policy")
    policy_config: PolicyConfig = Field(..., description="Policy configuration")
    description: Optional[str] = Field(default=None, max_length=500, description="Policy description")
    is_active: bool = Field(default=True, description="Whether policy is active")
    priority: int = Field(default=0, ge=0, le=100, description="Priority (higher = earlier execution)")
    
    @field_validator('policy_name')
    @classmethod
    def validate_policy_name(cls, v: str) -> str:
        """Ensure policy name is clean and valid"""
        v = v.strip()
        if not v:
            raise ValueError("Policy name cannot be empty")
        # Replace spaces with underscores for consistency
        return v.replace(' ', '_').lower()


class BusinessPolicyCreate(BusinessPolicyBase):
    """Model for creating new business policies"""
    created_by: Optional[str] = Field(default=None, description="User who created policy")
    version: int = Field(default=1, ge=1, description="Policy version")


class BusinessPolicy(BusinessPolicyBase):
    """Complete business policy with database fields"""
    id: int = Field(..., description="Database primary key")
    version: int = Field(..., ge=1, description="Policy version")
    created_by: Optional[str] = Field(default=None)
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True


class BusinessPolicyUpdate(BaseModel):
    """Model for updating business policies"""
    policy_config: Optional[PolicyConfig] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    priority: Optional[int] = Field(default=None, ge=0, le=100)


class BusinessPolicySummary(BaseModel):
    """Lightweight policy summary for listings"""
    id: int
    policy_name: str
    policy_type: PolicyType
    is_active: bool
    priority: int
    version: int
    updated_at: datetime
    
    class Config:
        from_attributes = True


class PolicyEvaluationResult(BaseModel):
    """Result of applying a policy to a complaint"""
    policy_id: int
    policy_name: str
    policy_type: PolicyType
    matched: bool = Field(..., description="Whether policy conditions were met")
    adjustment_value: Optional[float] = Field(default=None, description="Score adjustment if applicable")
    reasoning: Optional[str] = Field(default=None, description="Why policy matched/didn't match")
    metadata: Optional[Dict[str, Any]] = Field(default=None)
