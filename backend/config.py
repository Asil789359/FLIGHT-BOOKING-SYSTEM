from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://user:password@localhost/travel_booking"
    
    # JWT
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # Dodo Payment
    dodo_payment_api_key: Optional[str] = None
    dodo_payment_secret: Optional[str] = None
    dodo_payment_webhook_secret: Optional[str] = None
    
    # Redis (for caching and sessions)
    redis_url: str = "redis://localhost:6379"
    
    # Email (for notifications)
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    
    class Config:
        env_file = ".env"

settings = Settings()
