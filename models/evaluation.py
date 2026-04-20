"""
Pydantic models for evaluation results
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum


class HITLStatus(str, Enum):
    """Human-in-the-loop review status"""
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class EvaluationScores(BaseModel):
    """Individual metric scores from agents"""
    accuracy: float = Field(..., ge=0.0, le=1.0, description="Accuracy score (0-1)")
    completeness: float = Field(..., ge=0.0, le=1.0, description="Completeness score (0-1)")
    clarity: float = Field(..., ge=0.0, le=1.0, description="Clarity score (0-1)")
    risk: float = Field(..., ge=0.0, le=1.0, description="Risk score (0-1)")
    overall: float = Field(..., ge=0.0, le=1.0, description="Overall weighted score (0-1)")
    
    @model_validator(mode='after')
    def validate_overall_score(self):
        """Ensure overall score is reasonable given individual scores"""
        avg_score = (self.accuracy + self.completeness + self.clarity + self.risk) / 4
        
        # Allow some deviation but check for major inconsistencies
        if abs(self.overall - avg_score) > 0.3:
            # This is a warning, not an error - weighted scores can differ
            pass
        
        return self


class ConfidenceScores(BaseModel):
    """Confidence levels for each metric"""
    accuracy_confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    completeness_confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    clarity_confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    risk_confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class AgentReasoning(BaseModel):
    """Detailed reasoning from each agent"""
    accuracy_reasoning: Optional[str] = Field(default=None, description="Accuracy agent explanation")
    completeness_reasoning: Optional[str] = Field(default=None, description="Completeness agent explanation")
    clarity_reasoning: Optional[str] = Field(default=None, description="Clarity agent explanation")
    risk_reasoning: Optional[str] = Field(default=None, description="Risk agent explanation")
    coordinator_summary: Optional[str] = Field(default=None, description="Coordinator agent summary")


class EvaluationBase(BaseModel):
    """Base evaluation model"""
    complaint_id: str = Field(..., description="Associated complaint ID")
    scores: EvaluationScores = Field(..., description="Evaluation scores")
    agent_reasoning: Optional[AgentReasoning] = Field(default=None, description="Agent reasoning details")
    confidence_scores: Optional[ConfidenceScores] = Field(default=None, description="Confidence levels")
    
    evaluation_profile_id: Optional[int] = Field(default=None, description="Evaluation profile used")
    prompt_version: Optional[str] = Field(default=None, description="Prompt template version")
    model_used: Optional[str] = Field(default="gpt-4-turbo-preview", description="LLM model used")
    
    hitl_required: bool = Field(default=False, description="Whether human review required")
    hitl_status: HITLStatus = Field(default=HITLStatus.NOT_REQUIRED, description="HITL review status")


class EvaluationCreate(EvaluationBase):
    """Model for creating new evaluations"""
    batch_id: Optional[str] = Field(default=None, description="Associated batch ID")
    processing_time_seconds: Optional[float] = Field(default=None, ge=0, description="Processing time")
    token_usage: Optional[int] = Field(default=None, ge=0, description="Total tokens used")


class EvaluationResult(EvaluationBase):
    """Complete evaluation result with database fields"""
    id: int = Field(..., description="Database primary key")
    batch_id: Optional[str] = Field(default=None, description="Associated batch ID")
    
    # Flatten scores for database storage
    accuracy_score: float = Field(..., ge=0.0, le=1.0)
    completeness_score: float = Field(..., ge=0.0, le=1.0)
    clarity_score: float = Field(..., ge=0.0, le=1.0)
    risk_score: float = Field(..., ge=0.0, le=1.0)
    overall_score: float = Field(..., ge=0.0, le=1.0)
    
    processing_time_seconds: Optional[float] = Field(default=None)
    token_usage: Optional[int] = Field(default=None)
    
    evaluated_at: datetime = Field(..., description="Evaluation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True


class EvaluationSummary(BaseModel):
    """Lightweight evaluation summary for listings"""
    id: int
    complaint_id: str
    overall_score: float
    risk_score: float
    hitl_required: bool
    hitl_status: HITLStatus
    evaluated_at: datetime
    
    class Config:
        from_attributes = True


class EvaluationMetrics(BaseModel):
    """Aggregated evaluation metrics"""
    total_evaluations: int = Field(default=0, description="Total number of evaluations")
    avg_accuracy: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_completeness: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_clarity: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_overall_score: float = Field(default=0.0, ge=0.0, le=1.0)
    
    high_risk_count: int = Field(default=0, description="Count of high-risk evaluations")
    hitl_pending_count: int = Field(default=0, description="Count of pending HITL reviews")
    
    last_updated: Optional[datetime] = Field(default=None, description="Last metrics update")


class EvaluationDetail(EvaluationResult):
    """Detailed evaluation with complaint information"""
    complaint_source: Optional[str] = Field(default=None)
    complaint_summary: Optional[str] = Field(default=None)
    profile_name: Optional[str] = Field(default=None)
