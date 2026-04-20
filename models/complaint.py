"""
Pydantic models for complaint data
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum


class ComplaintSource(str, Enum):
    """Source system for complaint summaries"""
    SCRIBE = "SCRIBE"
    TRACE = "TRACE"
    OTHER = "OTHER"


class ComplaintBase(BaseModel):
    """Base complaint model with shared fields"""
    complaint_id: str = Field(..., min_length=1, max_length=100, description="Unique complaint identifier")
    source: ComplaintSource = Field(..., description="Source system (SCRIBE/TRACE/OTHER)")
    original_text: str = Field(..., min_length=10, description="Original complaint text")
    summary_text: str = Field(..., min_length=10, description="Generated summary text")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata (JSON)")
    
    @field_validator('original_text', 'summary_text')
    @classmethod
    def validate_text_not_empty(cls, v: str) -> str:
        """Ensure text fields are not just whitespace"""
        if not v or not v.strip():
            raise ValueError("Text field cannot be empty or whitespace only")
        return v.strip()
    
    @field_validator('metadata')
    @classmethod
    def validate_metadata(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Validate metadata is serializable"""
        if v is not None and not isinstance(v, dict):
            raise ValueError("Metadata must be a dictionary")
        return v


class ComplaintCreate(ComplaintBase):
    """Model for creating new complaints"""
    submitted_at: Optional[datetime] = Field(default=None, description="Submission timestamp")


class Complaint(ComplaintBase):
    """Complete complaint model with database fields"""
    submitted_at: datetime = Field(..., description="Submission timestamp")
    created_at: datetime = Field(..., description="Database creation timestamp")
    
    class Config:
        from_attributes = True  # Enable ORM mode for SQLite Row objects


class ComplaintWithEvaluation(Complaint):
    """Complaint with associated evaluation results"""
    evaluation_count: int = Field(default=0, description="Number of evaluations")
    latest_evaluation_id: Optional[int] = Field(default=None, description="Latest evaluation ID")
    latest_overall_score: Optional[float] = Field(default=None, description="Latest overall score")
    hitl_required: Optional[bool] = Field(default=None, description="Whether HITL review required")


class ComplaintSummary(BaseModel):
    """Lightweight complaint summary for listings"""
    complaint_id: str
    source: ComplaintSource
    summary_text: str = Field(..., max_length=200, description="Truncated summary")
    submitted_at: datetime
    evaluation_status: Optional[str] = Field(default=None, description="Latest evaluation status")
    
    class Config:
        from_attributes = True
