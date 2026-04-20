"""
Pydantic models for batch processing
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class BatchStatusEnum(str, Enum):
    """Status of batch processing"""
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class BatchBase(BaseModel):
    """Base batch model"""
    batch_id: str = Field(..., min_length=1, description="Unique batch identifier")
    total_count: int = Field(..., gt=0, description="Total number of complaints in batch")
    evaluation_profile_id: Optional[int] = Field(default=None, description="Evaluation profile to use")
    submitted_by: Optional[str] = Field(default=None, description="User who submitted batch")


class BatchCreate(BaseModel):
    """Model for creating new batch"""
    complaints: List[Dict[str, Any]] = Field(..., min_items=1, description="List of complaints to evaluate")
    evaluation_profile_id: Optional[int] = Field(default=None, description="Profile to use (default if None)")
    submitted_by: Optional[str] = Field(default=None)
    
    @field_validator('complaints')
    @classmethod
    def validate_complaints(cls, v: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Validate complaint data"""
        if not v:
            raise ValueError("Complaints list cannot be empty")
        
        for i, complaint in enumerate(v):
            if 'complaint_id' not in complaint:
                raise ValueError(f"Complaint {i} missing 'complaint_id' field")
            if 'summary_text' not in complaint:
                raise ValueError(f"Complaint {i} missing 'summary_text' field")
        
        return v


class BatchStatus(BatchBase):
    """Complete batch status with database fields"""
    status: BatchStatusEnum = Field(..., description="Current batch status")
    
    # Progress tracking
    processed_count: int = Field(default=0, ge=0, description="Number processed so far")
    success_count: int = Field(default=0, ge=0, description="Number of successful evaluations")
    failure_count: int = Field(default=0, ge=0, description="Number of failed evaluations")
    
    # Performance metrics
    started_at: Optional[datetime] = Field(default=None, description="Processing start time")
    completed_at: Optional[datetime] = Field(default=None, description="Processing completion time")
    avg_processing_time: Optional[float] = Field(default=None, ge=0, description="Average time per complaint (seconds)")
    total_tokens_used: Optional[int] = Field(default=None, ge=0, description="Total tokens consumed")
    estimated_cost: Optional[float] = Field(default=None, ge=0, description="Estimated API cost (USD)")
    
    # Error handling
    error_message: Optional[str] = Field(default=None, description="Error message if failed")
    failed_complaint_ids: Optional[List[str]] = Field(default=None, description="IDs of failed complaints")
    
    created_at: datetime = Field(..., description="Batch creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True


class BatchStatusUpdate(BaseModel):
    """Model for updating batch status"""
    status: Optional[BatchStatusEnum] = None
    processed_count: Optional[int] = Field(default=None, ge=0)
    success_count: Optional[int] = Field(default=None, ge=0)
    failure_count: Optional[int] = Field(default=None, ge=0)
    error_message: Optional[str] = None


class BatchProgress(BaseModel):
    """Real-time batch progress information"""
    batch_id: str
    status: BatchStatusEnum
    total_count: int
    processed_count: int
    success_count: int
    failure_count: int
    progress_percentage: float = Field(..., ge=0.0, le=100.0, description="Progress percentage")
    estimated_time_remaining: Optional[int] = Field(default=None, description="Estimated seconds remaining")
    
    @property
    def is_complete(self) -> bool:
        """Check if batch is complete"""
        return self.status in [BatchStatusEnum.COMPLETED, BatchStatusEnum.FAILED, BatchStatusEnum.CANCELLED]


class BatchSummary(BaseModel):
    """Lightweight batch summary for listings"""
    batch_id: str
    status: BatchStatusEnum
    total_count: int
    processed_count: int
    success_count: int
    failure_count: int
    created_at: datetime
    completed_at: Optional[datetime]
    
    @property
    def success_rate(self) -> Optional[float]:
        """Calculate success rate"""
        if self.processed_count == 0:
            return None
        return (self.success_count / self.processed_count) * 100
    
    class Config:
        from_attributes = True


class BatchDetailedStatus(BatchStatus):
    """Detailed batch status with evaluation results"""
    profile_name: Optional[str] = Field(default=None, description="Evaluation profile name")
    complaint_ids: Optional[List[str]] = Field(default=None, description="All complaint IDs in batch")
    successful_ids: Optional[List[str]] = Field(default=None, description="Successfully evaluated IDs")


class BatchMetrics(BaseModel):
    """Aggregated metrics for batch processing"""
    total_batches: int = Field(default=0, description="Total batches processed")
    completed_batches: int = Field(default=0)
    failed_batches: int = Field(default=0)
    
    total_complaints_processed: int = Field(default=0)
    avg_batch_processing_time: Optional[float] = Field(default=None, description="Average batch time (seconds)")
    avg_success_rate: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    
    total_tokens_used: int = Field(default=0)
    total_estimated_cost: float = Field(default=0.0, ge=0)


class BatchSubmissionResponse(BaseModel):
    """Response after batch submission"""
    batch_id: str
    status: BatchStatusEnum
    total_count: int
    message: str = Field(default="Batch submitted successfully")
    estimated_completion_time: Optional[datetime] = Field(default=None)
