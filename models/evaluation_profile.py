"""
Pydantic models for evaluation profiles
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Dict, List, Optional
from datetime import datetime
from enum import Enum


class MetricWeights(BaseModel):
    """Weights for different evaluation metrics"""
    accuracy: float = Field(default=0.25, ge=0.0, le=1.0, description="Accuracy weight")
    completeness: float = Field(default=0.25, ge=0.0, le=1.0, description="Completeness weight")
    clarity: float = Field(default=0.25, ge=0.0, le=1.0, description="Clarity weight")
    risk: float = Field(default=0.25, ge=0.0, le=1.0, description="Risk weight")
    
    @model_validator(mode='after')
    def validate_weights_sum(self):
        """Ensure weights sum to approximately 1.0"""
        total = self.accuracy + self.completeness + self.clarity + self.risk
        
        if not (0.95 <= total <= 1.05):  # Allow small floating point errors
            raise ValueError(
                f"Metric weights must sum to 1.0 (got {total:.3f}). "
                f"Current: accuracy={self.accuracy}, completeness={self.completeness}, "
                f"clarity={self.clarity}, risk={self.risk}"
            )
        
        return self


class HITLTriggerRules(BaseModel):
    """Rules for triggering human-in-the-loop review"""
    risk_above: Optional[float] = Field(default=0.7, ge=0.0, le=1.0, description="Trigger if risk score above this")
    overall_below: Optional[float] = Field(default=0.5, ge=0.0, le=1.0, description="Trigger if overall score below this")
    accuracy_below: Optional[float] = Field(default=0.4, ge=0.0, le=1.0, description="Trigger if accuracy below this")
    completeness_below: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    clarity_below: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    
    # Additional trigger conditions
    any_score_below: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Trigger if ANY score below this")
    confidence_below: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Trigger if confidence below this")


class EvaluationProfileBase(BaseModel):
    """Base evaluation profile model"""
    profile_name: str = Field(..., min_length=1, max_length=100, description="Unique profile name")
    description: Optional[str] = Field(default=None, max_length=500)
    
    metrics_enabled: List[str] = Field(
        default=["accuracy", "completeness", "clarity", "risk"],
        description="Metrics to evaluate"
    )
    metric_weights: MetricWeights = Field(..., description="Weights for each metric")
    
    risk_threshold: float = Field(default=0.7, ge=0.0, le=1.0, description="Risk threshold for flagging")
    min_acceptable_score: float = Field(default=0.6, ge=0.0, le=1.0, description="Minimum acceptable overall score")
    
    hitl_trigger_rules: HITLTriggerRules = Field(..., description="HITL trigger conditions")
    
    is_active: bool = Field(default=True, description="Whether profile is active")
    is_default: bool = Field(default=False, description="Whether this is the default profile")
    
    @field_validator('metrics_enabled')
    @classmethod
    def validate_metrics(cls, v: List[str]) -> List[str]:
        """Ensure valid metrics are specified"""
        valid_metrics = {"accuracy", "completeness", "clarity", "risk"}
        
        if not v:
            raise ValueError("At least one metric must be enabled")
        
        invalid_metrics = set(v) - valid_metrics
        if invalid_metrics:
            raise ValueError(f"Invalid metrics: {invalid_metrics}. Valid: {valid_metrics}")
        
        return v
    
    @field_validator('profile_name')
    @classmethod
    def validate_profile_name(cls, v: str) -> str:
        """Clean and validate profile name"""
        v = v.strip()
        if not v:
            raise ValueError("Profile name cannot be empty")
        return v.replace(' ', '_').lower()


class EvaluationProfileCreate(EvaluationProfileBase):
    """Model for creating new evaluation profiles"""
    pass


class EvaluationProfile(EvaluationProfileBase):
    """Complete evaluation profile with database fields"""
    id: int = Field(..., description="Database primary key")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True


class EvaluationProfileUpdate(BaseModel):
    """Model for updating evaluation profiles"""
    description: Optional[str] = None
    metrics_enabled: Optional[List[str]] = None
    metric_weights: Optional[MetricWeights] = None
    risk_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    min_acceptable_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    hitl_trigger_rules: Optional[HITLTriggerRules] = None
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None


class EvaluationProfileSummary(BaseModel):
    """Lightweight profile summary for listings"""
    id: int
    profile_name: str
    description: Optional[str]
    risk_threshold: float
    is_active: bool
    is_default: bool
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ProfileUsageStats(BaseModel):
    """Statistics for profile usage"""
    profile_id: int
    profile_name: str
    total_evaluations: int = Field(default=0, description="Total evaluations using this profile")
    avg_overall_score: Optional[float] = Field(default=None, description="Average overall score")
    hitl_trigger_rate: Optional[float] = Field(default=None, description="Percentage triggering HITL")
    last_used: Optional[datetime] = Field(default=None, description="Last usage timestamp")
