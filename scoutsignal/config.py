from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "sqlite:///./scoutsignal.db"
    monitor_mode: Literal["mock", "changedetection"] = "mock"
    changedetection_url: str = "http://127.0.0.1:5000"
    changedetection_api_key: str = ""
    changedetection_browser: bool = False
    llm_mode: Literal["mock", "ollama", "compatible", "openai", "anthropic"] = "mock"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b-instruct-q4_K_M"
    ollama_connect_timeout_seconds: float = Field(default=2, gt=0, le=10)
    ollama_generation_timeout_seconds: float = Field(default=120, gt=0, le=270)
    ollama_max_retries: int = Field(default=1, ge=0, le=3)
    ollama_keep_alive_seconds: int | None = Field(default=None, ge=0, le=1800)
    ollama_quality_arm: Literal["legacy", "A", "B", "C", "D", "E"] = "legacy"
    ollama_num_ctx: int | None = Field(default=None, ge=2048, le=8192)
    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("")
    openai_api_key: SecretStr = SecretStr("")
    anthropic_api_key: SecretStr = SecretStr("")
    llm_timeout_seconds: float = Field(default=30, gt=0, le=120)
    llm_max_output_tokens: int = Field(default=2048, ge=128, le=16384)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_input_usd_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    llm_output_usd_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    llm_monthly_workspace_budget_usd: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    llm_model: str = ""
    auth_mode: Literal["demo", "authenticated"] = "demo"
    environment: Literal["development", "production"] = "development"
    session_hours: int = 24
    worker_poll_seconds: float = 2
    worker_timeout_seconds: int = 180
    worker_max_attempts: int = 4

    @model_validator(mode="after")
    def validate_runtime(self):
        if self.environment == "production" and self.auth_mode != "authenticated":
            raise ValueError("Production requires authenticated mode.")
        if (
            min(
                self.session_hours,
                self.worker_poll_seconds,
                self.worker_timeout_seconds,
                self.worker_max_attempts,
            )
            <= 0
            or self.worker_timeout_seconds >= 290
        ):
            raise ValueError("Invalid session or worker limits.")
        if self.llm_monthly_workspace_budget_usd is not None and (
            self.llm_input_usd_per_million is None or self.llm_output_usd_per_million is None
        ):
            raise ValueError("An AI budget requires both token prices.")
        if self.llm_mode in ("openai", "anthropic") and (
            self.llm_timeout_seconds * (self.llm_max_retries + 1)
            + sum(min(8, 2**i) for i in range(self.llm_max_retries))
            >= 270
        ):
            raise ValueError("The provider timeout and retries must fit within the workflow lease.")
        return self
