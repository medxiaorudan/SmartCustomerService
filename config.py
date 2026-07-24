import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path("data")
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    "COM1",
    "COM2",
    "COM3",
    "COM4",
    "COM5",
    "COM6",
    "COM7",
    "COM8",
    "COM9",
    "LPT1",
    "LPT2",
    "LPT3",
    "LPT4",
    "LPT5",
    "LPT6",
    "LPT7",
    "LPT8",
    "LPT9",
}
_INVALID_WINDOWS_PATH_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if value is None or not value.strip():
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _load_config_list(name: str) -> list[dict]:
    raw_value = _require_env(name)

    try:
        parsed = json.loads(raw_value)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{name} must be valid JSON: {exc.msg}") from exc

    if not isinstance(parsed, list) or not parsed or not isinstance(parsed[0], dict):
        raise RuntimeError(f"{name} must be a non-empty JSON array of objects")

    missing_keys = [key for key in ("base_url", "model") if not parsed[0].get(key)]
    if missing_keys:
        raise RuntimeError(f"{name} is missing required keys: {', '.join(missing_keys)}")

    return parsed


EMB_CONFIG_LIST = _load_config_list("EMB_CONFIG_LIST")
CONFIG_LIST = _load_config_list("CONFIG_LIST")
ADMIN_PASSWORD = _require_env("ADMIN_PASSWORD")
JWT_SECRET = _require_env("JWT_SECRET")


def sanitize_company_name(company_name: str) -> str:
    sanitized = _INVALID_WINDOWS_PATH_CHARS.sub("_", company_name).strip().rstrip(". ")
    if not sanitized:
        raise ValueError("Company name must contain at least one valid character")
    if sanitized.upper() in WINDOWS_RESERVED_NAMES:
        sanitized = f"company_{sanitized}"
    return sanitized
