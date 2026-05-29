import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

try:
    from dotenv import load_dotenv as _load_dotenv
except ImportError:
    _load_dotenv = None

try:
    import keyring
    _HAS_KEYRING = True
except ImportError:
    keyring = None
    _HAS_KEYRING = False

_ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")


def load_environment() -> None:
    if _load_dotenv is not None:
        _load_dotenv(_ENV_PATH)
        logger.debug("Loaded .env using python-dotenv from %s", _ENV_PATH)
        return
    if not os.path.isfile(_ENV_PATH):
        logger.debug(".env file not found at %s", _ENV_PATH)
        return
    try:
        with open(_ENV_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, value = line.split("=", 1)
                name = name.strip()
                value = value.strip().strip('"').strip("'")
                if name and value and os.getenv(name) is None:
                    os.environ[name] = value
        logger.debug("Loaded .env fallback from %s", _ENV_PATH)
    except Exception as exc:
        logger.warning("读取 .env 失败：%s", exc)


load_environment()


def get_saved_api_key() -> Optional[str]:
    if _HAS_KEYRING:
        try:
            return keyring.get_password("编程检测流", "api_key")
        except Exception as exc:
            logger.warning("读取 keyring API Key 失败：%s", exc)
    return os.getenv("API_KEY") or os.getenv("DASHSCOPE_API_KEY") or os.getenv("QIANWEN_API_KEY") or os.getenv("OPENAI_API_KEY")


def save_api_key(api_key: str) -> bool:
    if _HAS_KEYRING:
        try:
            keyring.set_password("编程检测流", "api_key", api_key)
            return True
        except Exception as exc:
            logger.warning("保存 API Key 到 keyring 失败：%s", exc)
    try:
        with open(_ENV_PATH, "a", encoding="utf-8") as f:
            f.write(f"API_KEY={api_key}\n")
        return True
    except Exception as exc:
        logger.warning("保存 API Key 到 .env 失败：%s", exc)
        return False


class EnvironmentConfig:
    """读取环境变量配置，用于调用千问模型 API。"""

    API_KEY_DEFAULT = ""
    API_KEY_NAME = "DASHSCOPE API KEY"
    FALLBACK_KEY_NAMES = ["QIANWEN_API_KEY", "OPENAI_API_KEY"]
    MODEL_NAME = "QIANWEN_MODEL"
    API_URL_NAME = "QIANWEN_API_URL"
    API_URL_DEFAULT = "https://api.openai.com/v1/chat/completions"

    # ── 内部备用 Key（仅供内部使用，勿对外分享）────────────────────────────
    _INTERNAL_FALLBACK_KEY = "sk-c2706aac83bf4d4f97e1b370577f2527"

    def __init__(self):
        self.api_key = get_saved_api_key() or self.API_KEY_DEFAULT
        self.api_key = self.api_key.strip()
        self.model = os.getenv(self.MODEL_NAME, "qwen3.5-omni-plus-2026-03-15").strip()
        self.api_url = os.getenv(self.API_URL_NAME, self.API_URL_DEFAULT).strip()

    def validate(self) -> None:
        """验证 API Key 有效性，若为空则尝试内部备用 Key"""
        if not self.api_key:
            if self._INTERNAL_FALLBACK_KEY:
                self.api_key = self._INTERNAL_FALLBACK_KEY
                logger.info("API Key 为空，使用内部备用 Key")
            else:
                raise EnvironmentError(
                    f"请在设置页输入 API Key，或配置环境变量 {', '.join(self.FALLBACK_KEY_NAMES)}。"
                )
        if any(ord(char) > 127 for char in self.api_key):
            raise EnvironmentError(
                "API Key 包含非 ASCII 字符，请检查复制内容中是否有多余空格或中文标点。"
            )
        if not self.model:
            raise EnvironmentError(f"请配置环境变量 {self.MODEL_NAME}。")
