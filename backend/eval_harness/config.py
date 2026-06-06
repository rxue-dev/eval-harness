from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://evalharness:evalharness@localhost:5432/evalharness"
    llm_provider: str = "mock"  # mock | anthropic | openai
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    auto_seed: bool = True
    api_base: str = "http://localhost:8000"

    # Default model name used by the LLM judge metric
    judge_model: str = "claude-sonnet-4-5-20250929"


settings = Settings()
