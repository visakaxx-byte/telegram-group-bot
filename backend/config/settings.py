"""
Configuration management using Pydantic Settings.
"""
from pathlib import Path
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    Uses Pydantic Settings to load configuration from:
    1. Environment variables
    2. .env file (if present)
    """

    model_config = SettingsConfigDict(
        env_file=(
            str(PROJECT_ROOT / ".env"),
            str(BACKEND_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

    # Application Environment
    APP_ENV: str = Field(default="development", description="Application environment")

    # Debug Configuration
    REMOVE_THINK_TAGS: bool = Field(
        default=False,
        description="Remove <think> tags from LLM responses (set to True for production)"
    )

    # Logging Configuration
    LOG_LEVEL: str = Field(default="INFO", description="Logging level")
    LOG_DIR: str = Field(
        default_factory=lambda: str(Path(__file__).parent.parent / "logs"),
        description="Directory for log files"
    )

    # Database Configuration
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5433/telegram_group_bot",
        description="PostgreSQL database URL"
    )

    # Redis Configuration
    REDIS_URL: str = Field(
        default="redis://localhost:6380/0",
        description="Redis connection URL"
    )

    # Telegram Bot Configuration
    BOT_TOKEN: str = Field(default="", description="Telegram Bot token from @BotFather")
    BOT_MODE: str = Field(default="bot", description="Bot mode: 'bot' or 'user'")
    TELEGRAM_API_ID: int = Field(default=0, description="Telegram API ID")
    TELEGRAM_API_HASH: str = Field(default="", description="Telegram API hash")
    TELEGRAM_PHONE: str = Field(default="", description="Phone number for user mode")
    TELEGRAM_SESSION_NAME: str = Field(default="sessions/bot_session", description="Session file path")

    # LLM Configuration
    LLM_PROVIDER: str = Field(default="doubao", description="LLM provider: doubao, openai, anthropic")
    LLM_MODEL: str = Field(default="doubao-pro-32k", description="LLM model name")
    LLM_TEMPERATURE: float = Field(default=0.7, description="LLM temperature")
    LLM_MAX_TOKENS: int = Field(default=2000, description="LLM max tokens")

    # Doubao specific
    DOUBAO_ENDPOINT: str = Field(
        default="https://ark.cn-beijing.volces.com/api/v3",
        description="Doubao API endpoint"
    )
    DOUBAO_MODEL_ID: str = Field(default="", description="Doubao model ID")

    # RAG Configuration
    RAG_ENABLED: bool = Field(default=True, description="Enable RAG")
    RAG_COLLECTION_NAME: str = Field(default="telegram_group_kb", description="ChromaDB collection name")
    RAG_CHUNK_SIZE: int = Field(default=500, description="Text chunk size")
    RAG_CHUNK_OVERLAP: int = Field(default=50, description="Text chunk overlap")
    RAG_TOP_K: int = Field(default=3, description="Number of top results")
    RAG_SIMILARITY_THRESHOLD: float = Field(default=0.7, description="Similarity threshold")

    # Translation Configuration
    TRANSLATION_ENABLED: bool = Field(default=True, description="Enable translation")
    TRANSLATION_SOURCE_LANG: str = Field(default="zh", description="Source language")
    TRANSLATION_TARGET_LANG: str = Field(default="ru", description="Target language")

    # Auto Reply Configuration
    AUTO_REPLY_ENABLED: bool = Field(default=True, description="Enable auto reply")
    TYPING_DELAY: bool = Field(default=True, description="Simulate typing delay")
    MIN_TYPING_TIME: int = Field(default=2, description="Min typing time in seconds")
    MAX_TYPING_TIME: int = Field(default=5, description="Max typing time in seconds")
    REPLY_DELAY_MIN: int = Field(default=3, description="Min reply delay in seconds")
    REPLY_DELAY_MAX: int = Field(default=8, description="Max reply delay in seconds")

    # Service Request Configuration
    AUTO_CREATE_TICKET: bool = Field(default=True, description="Auto create service tickets")
    TICKET_TIMEOUT_HOURS: int = Field(default=24, description="Ticket timeout in hours")

    # CORS Configuration
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:5174", "http://localhost:3000"],
        description="Allowed CORS origins"
    )

    # OpenAI / LLM Configuration
    OPENAI_API_KEY: Optional[str] = Field(
        default=None,
        description="OpenAI API key for LLM"
    )
    OPENAI_BASE_URL: Optional[str] = Field(
        default=None,
        description="Custom OpenAI API base URL (e.g., for Doubao)"
    )
    OPENAI_MODEL: Optional[str] = Field(
        default=None,
        description="Model name for LLM (e.g., Doubao-Seed-2.0-pro)"
    )

    # Embeddings Configuration (separate from LLM)
    EMBEDDING_API_KEY: Optional[str] = Field(
        default=None,
        description="API key for embeddings (Doubao, etc.)"
    )
    EMBEDDING_BASE_URL: Optional[str] = Field(
        default=None,
        description="Base URL for embeddings API"
    )
    EMBEDDING_MODEL: Optional[str] = Field(
        default=None,
        description="Model name for embeddings"
    )

    # ChromaDB Configuration
    CHROMA_PERSIST_DIR: str = Field(
        default_factory=lambda: str(Path(__file__).parent.parent / "chroma_db"),
        description="Directory for ChromaDB persistence"
    )

    # API Configuration
    API_HOST: str = Field(default="0.0.0.0", description="API server host")
    API_PORT: int = Field(default=8000, description="API server port")

    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.APP_ENV.lower() == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.APP_ENV.lower() == "development"

    @property
    def server_host(self) -> str:
        """Alias for API_HOST"""
        return self.API_HOST

    @property
    def server_port(self) -> int:
        """Alias for API_PORT"""
        return self.API_PORT

    @property
    def server_reload(self) -> bool:
        """Enable reload in development"""
        return self.is_development

    @property
    def cors_origins(self) -> list[str]:
        """Get CORS origins"""
        return self.CORS_ORIGINS

    @property
    def log_level(self) -> str:
        """Get log level"""
        return self.LOG_LEVEL


# Global settings instance
settings = Settings()
