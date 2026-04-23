from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from cryptography.fernet import Fernet


class Settings(BaseSettings):
    # App
    ENV: str = "production"
    DEBUG: bool = False
    SERVER_DOMAIN: str = "https://api.yourdomain.tn"
    CORS_ORIGINS: str = "http://localhost:3000"

    # Database
    DATABASE_URL: str

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"

    # JWT
    JWT_SECRET_KEY: str

    # Encryption
    ENCRYPTION_KEY: str

    # WhatsApp
    WHATSAPP_ACCESS_TOKEN: str
    WHATSAPP_APP_SECRET: str
    WHATSAPP_VERIFY_TOKEN: str
    WHATSAPP_PHONE_NUMBER_ID: str

    # OpenAI
    OPENAI_API_KEY: str
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_VISION_MODEL: str = "gpt-4o"

    # Sentry (optional)
    SENTRY_DSN: str | None = None

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)

    @field_validator("ENCRYPTION_KEY")
    @classmethod
    def validate_fernet_key(cls, v: str) -> str:
        try:
            Fernet(v.encode() if isinstance(v, str) else v)
        except Exception:
            raise ValueError(
                "ENCRYPTION_KEY must be a valid Fernet key. "
                "Run: python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
            )
        return v

    def get_fernet(self) -> Fernet:
        key = self.ENCRYPTION_KEY.encode() if isinstance(self.ENCRYPTION_KEY, str) else self.ENCRYPTION_KEY
        return Fernet(key)

    def encrypt(self, value: str) -> str:
        return self.get_fernet().encrypt(value.encode()).decode()

    def decrypt(self, value: str) -> str:
        return self.get_fernet().decrypt(value.encode()).decode()


settings = Settings()
