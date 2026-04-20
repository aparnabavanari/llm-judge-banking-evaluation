"""
Pydantic models for prompt templates
"""
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class AgentType(str, Enum):
    """Type of evaluation agent"""
    ACCURACY = "accuracy"
    COMPLETENESS = "completeness"
    CLARITY = "clarity"
    RISK = "risk"
    COORDINATOR = "coordinator"


class PromptTemplateBase(BaseModel):
    """Base prompt template model"""
    template_name: str = Field(..., min_length=1, max_length=100, description="Template name")
    agent_type: AgentType = Field(..., description="Agent this prompt is for")
    prompt_text: str = Field(..., min_length=20, description="Main prompt text")
    system_message: Optional[str] = Field(default=None, description="System message for LLM")
    
    variables: List[str] = Field(
        default_factory=list,
        description="Required variables in template (e.g., ['complaint_text', 'summary_text'])"
    )
    
    description: Optional[str] = Field(default=None, max_length=500, description="Template description")
    is_active: bool = Field(default=True, description="Whether template is active")
    
    @field_validator('prompt_text')
    @classmethod
    def validate_prompt_text(cls, v: str) -> str:
        """Ensure prompt text is not empty"""
        if not v or not v.strip():
            raise ValueError("Prompt text cannot be empty")
        return v.strip()
    
    @field_validator('variables')
    @classmethod
    def validate_variables(cls, v: List[str]) -> List[str]:
        """Validate variable names"""
        # Check for common variables
        valid_variables = {
            "complaint_text",
            "summary_text",
            "original_complaint",
            "summary",
            "complaint_id",
            "source",
            "metadata",
            "previous_scores",
            "business_policies"
        }
        
        for var in v:
            if var not in valid_variables:
                # Warning, not error - allow custom variables
                pass
        
        return list(set(v))  # Remove duplicates


class PromptTemplateCreate(PromptTemplateBase):
    """Model for creating new prompt templates"""
    created_by: Optional[str] = Field(default=None, description="User who created template")
    parent_template_id: Optional[int] = Field(default=None, description="Parent template (for versioning)")
    version: int = Field(default=1, ge=1, description="Template version")


class PromptTemplate(PromptTemplateBase):
    """Complete prompt template with database fields"""
    id: int = Field(..., description="Database primary key")
    version: int = Field(..., ge=1, description="Template version")
    parent_template_id: Optional[int] = Field(default=None)
    
    # Performance tracking
    usage_count: int = Field(default=0, ge=0, description="Number of times used")
    avg_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Average confidence score")
    avg_processing_time: Optional[float] = Field(default=None, ge=0, description="Average processing time (seconds)")
    
    created_by: Optional[str] = Field(default=None)
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True


class PromptTemplateUpdate(BaseModel):
    """Model for updating prompt templates"""
    prompt_text: Optional[str] = Field(default=None, min_length=20)
    system_message: Optional[str] = None
    variables: Optional[List[str]] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class PromptTemplateSummary(BaseModel):
    """Lightweight template summary for listings"""
    id: int
    template_name: str
    agent_type: AgentType
    version: int
    is_active: bool
    usage_count: int
    avg_confidence: Optional[float]
    updated_at: datetime
    
    class Config:
        from_attributes = True


class PromptRenderResult(BaseModel):
    """Result of rendering a prompt with variables"""
    template_id: int
    template_name: str
    agent_type: AgentType
    rendered_prompt: str = Field(..., description="Prompt with variables substituted")
    rendered_system_message: Optional[str] = Field(default=None)
    variables_used: Dict[str, Any] = Field(..., description="Variables that were substituted")


class PromptPerformanceMetrics(BaseModel):
    """Performance metrics for a prompt template"""
    template_id: int
    template_name: str
    agent_type: AgentType
    version: int
    
    usage_count: int = Field(default=0)
    avg_confidence: Optional[float] = None
    avg_processing_time: Optional[float] = None
    avg_score: Optional[float] = Field(default=None, description="Average score produced by this prompt")
    
    # Comparison with other versions
    vs_previous_version_delta: Optional[float] = Field(
        default=None,
        description="Change in avg_score vs previous version"
    )
