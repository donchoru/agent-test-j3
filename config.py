import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class Config:
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "http://localhost:8000/v1")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "Qwen/Qwen3-8B")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "not-needed")
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.7"))
    LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "4096"))

    MAX_FILE_SIZE_KB: int = int(os.getenv("MAX_FILE_SIZE_KB", "100"))
    MAX_FILES_IN_CONTEXT: int = int(os.getenv("MAX_FILES_IN_CONTEXT", "20"))
    MAX_HISTORY_TURNS: int = int(os.getenv("MAX_HISTORY_TURNS", "20"))

    INCLUDE_EXTENSIONS: str = os.getenv(
        "INCLUDE_EXTENSIONS",
        ".py,.js,.ts,.jsx,.tsx,.html,.css,.json,.yaml,.yml,.toml,.md,.txt,.sh,.bat,.sql,.cfg,.ini",
    )


config = Config()
