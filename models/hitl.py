"""
Pydantic models for HITL (Human-in-the-Loop) workflow
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum


class HITLStatus(str, Enum):
    """Status of HITL review"""
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"
    COMPLETED = "completed"


class ReviewerDecision(str, Enum):
    """Reviewer's final decision"""
    APPROVE = "approved"
    REJECT = "rejected"
    ESCALATE = "escalated"
    REVISE = "revise"


class HITLQueueItemBase(BaseModel):
    """Base HITL queue item model"""
    complaint_id: str = Field(..., description="Associated complaint ID")
    evaluation_result_id: int = Field(..., description="Associated evaluation result ID")
    priority: int = Field(default=0, ge=0, le=100, description="Priority (higher = more urgent)")


class HITLQueueCreate(HITLQueueItemBase):
    """Model for adding items to HITL queue"""
    status: HITLStatus = Field(default=HITLStatus.PENDING)
    email_recipients: Optional[List[str]] = Field(default=None, description="Email addresses for notification")


class HITLQueueItem(HITLQueueItemBase):
    """Complete HITL queue item with database fields"""
    id: int = Field(..., description="Database primary key")
    status: HITLStatus = Field(..., description="Current review status")
    
    # Assignment
    assigned_to: Optional[str] = Field(default=None, description="Reviewer assigned to this item")
    assigned_at: Optional[datetime] = Field(default=None, description="Assignment timestamp")
    
    # Review details
    reviewer_decision: Optional[str] = Field(default=None, description="Final decision")
    reviewer_comments: Optional[str] = Field(default=None, description="Reviewer's comments")
    override_scores: Optional[Dict[str, float]] = Field(default=None, description="Manually adjusted scores")
    reviewed_at: Optional[datetime] = Field(default=None, description="Review completion timestamp")
    
    # Notification
    notification_sent: bool = Field(default=False, description="Whether notification was sent")
    notification_sent_at: Optional[datetime] = Field(default=None)
    email_recipients: Optional[List[str]] = Field(default=None)
    
    # Version for optimistic locking
    version: int = Field(default=1, ge=1, description="Version for concurrency control")
    
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True


class HITLQueueDetailed(HITLQueueItem):
    """HITL queue item with evaluation and complaint details"""
    complaint_source: Optional[str] = None
    complaint_summary: Optional[str] = None
    overall_score: Optional[float] = None
    risk_score: Optional[float] = None
    agent_reasoning: Optional[Dict[str, Any]] = None


class HITLReview(BaseModel):
    """Model for submitting HITL review"""
    complaint_id: str = Field(..., description="Complaint being reviewed")
    reviewer_decision: ReviewerDecision = Field(..., description="Reviewer's decision")
    reviewer_comments: str = Field(..., min_length=10, description="Reviewer's comments (required)")
    override_scores: Optional[Dict[str, float]] = Field(
        default=None,
        description="Manually adjusted scores (if any)"
    )
    version: int = Field(..., ge=1, description="Current version (for optimistic locking)")
    
    @field_validator('override_scores')
    @classmethod
    def validate_override_scores(cls, v: Optional[Dict[str, float]]) -> Optional[Dict[str, float]]:
        """Validate override scores are in valid range"""
        if v is None:
            return v
        
        valid_keys = {"accuracy", "completeness", "clarity", "risk", "overall"}
        
        for key, value in v.items():
            if key not in valid_keys:
                raise ValueError(f"Invalid score key: {key}. Valid keys: {valid_keys}")
            
            if not (0.0 <= value <= 1.0):
                raise ValueError(f"Score {key} must be between 0 and 1 (got {value})")
        
        return v


class HITLAssignment(BaseModel):
    """Model for assigning HITL item to reviewer"""
    complaint_id: str
    assigned_to: str = Field(..., min_length=1, description="Reviewer username/email")


class HITLQueueSummary(BaseModel):
    """Lightweight HITL queue summary"""
    id: int
    complaint_id: str
    status: HITLStatus
    priority: int
    assigned_to: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


class HITLMetrics(BaseModel):
    """Metrics for HITL workflow"""
    total_reviews: int = Field(default=0, description="Total HITL reviews")
    pending_count: int = Field(default=0, description="Pending reviews")
    under_review_count: int = Field(default=0, description="Currently under review")
    completed_count: int = Field(default=0, description="Completed reviews")
    
    approval_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Approval rate")
    avg_review_time_hours: Optional[float] = Field(default=None, ge=0, description="Average review time")
    
    # By reviewer
    reviews_by_reviewer: Optional[Dict[str, int]] = Field(default=None, description="Review counts by reviewer")


class HITLNotification(BaseModel):
    """Model for HITL notification"""
    complaint_id: str
    priority: int
    risk_score: float
    overall_score: float
    summary_preview: str = Field(..., max_length=200)
    recipients: List[str] = Field(..., min_items=1, description="Email recipients")
    dashboard_link: Optional[str] = Field(default=None, description="Link to review dashboard")
