from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

PROMPT_DIR = Path(__file__).parent


@lru_cache
def load_prompts(version: str = "v1") -> dict:
    data = yaml.safe_load((PROMPT_DIR / version / "prompts.yaml").read_text(encoding="utf-8"))
    return data


def prompt_version() -> str:
    return load_prompts()["version"]
