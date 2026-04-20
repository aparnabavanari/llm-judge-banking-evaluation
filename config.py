"""
Configuration management for Banking Evaluation System
"""
from pydantic_settings import BaseSettings
from typing import Optional
from pathlib import Path


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    # Application
    APP_NAME: str = "Banking Complaint Evaluation System"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    
    # Database
    DATABASE_PATH: str = "banking_eval.db"
    DATABASE_POOL_SIZE: int = 5
    DATABASE_TIMEOUT: float = 30.0
    
    # OpenAI Configuration
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4-turbo-preview"
    OPENAI_TEMPERATURE: float = 0.7
    OPENAI_MAX_TOKENS: int = 2000
    
    # Agent Configuration
    MAX_AGENT_RETRIES: int = 3
    AGENT_TIMEOUT: int = 60
    
    # Batch Processing
    BATCH_SIZE: int = 50
    MAX_CONCURRENT_EVALUATIONS: int = 5
    BATCH_PROCESSING_DELAY: float = 0.01  # Seconds between batches
    
    # HITL Configuration
    HITL_RISK_THRESHOLD: float = 0.7
    HITL_NOTIFICATION_EMAIL: Optional[str] = None
    HITL_NOTIFICATION_ENABLED: bool = True
    
    # Email Configuration (for notifications)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: Optional[str] = None
    
    # Audit & Logging
    AUDIT_LOG_ENABLED: bool = True
    AUDIT_LOG_FLUSH_INTERVAL: float = 2.0  # Seconds
    LOG_LEVEL: str = "INFO"
    
    # Metrics & Monitoring
    METRICS_UPDATE_INTERVAL: int = 300  # 5 minutes
    
    # API Configuration
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_WORKERS: int = 4
    
    # Streamlit UI
    STREAMLIT_PORT: int = 8501
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Global settings instance
settings = Settings()


def get_database_path() -> Path:
    """Get the absolute path to the database file"""
    return Path(settings.DATABASE_PATH).absolute()
