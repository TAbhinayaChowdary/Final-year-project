import os
from pydantic_settings import BaseSettings
from pydantic import Field

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Settings(BaseSettings):
    """
    Central configuration manager for the Job Tracker + AI Interview Assistant.
    Supports environment-based default loading and strict validation.
    """

    # ====== Application ======
    APP_NAME: str = Field(default="Smart Job Application Tracker", description="App display name")
    APP_ENV: str = Field(default="development", description="App environment: development/production")
    APP_DEBUG: bool = Field(default=True, description="Enable debug mode in development")

    # ====== Database Configuration ======
    DATABASE_URL: str = Field(default="postgresql://postgres:password@localhost:5432/jobtracker", description="PostgreSQL database URI")

    # ====== Google OAuth 2.0 ======
    GOOGLE_CLIENT_ID: str = Field(..., description="Google OAuth Client ID")
    GOOGLE_CLIENT_SECRET: str = Field(..., description="Google OAuth Client Secret")
    GOOGLE_REDIRECT_URI: str = Field(default="http://localhost:8000/auth/callback", description="Redirect URI after OAuth login")

    # ====== Gmail & Calendar ======
    GOOGLE_API_SCOPES: str = Field(
        default="https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/gmail.readonly",
        description="Google API Scopes for permissions"
    )

    # ====== OpenAI API ======
    OPENAI_API_KEY: str = Field(..., description="OpenAI key for AI interview assistant")

    # ====== Security ======
    SECRET_KEY: str = Field(default="CHANGE_THIS_SECRET_KEY", description="Used for JWT or session encryption")

    # ====== Frontend ======
    FRONTEND_URL: str = Field(default="http://localhost:8501", description="Default URL for Streamlit client")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Load global settings instance
settings = Settings()
