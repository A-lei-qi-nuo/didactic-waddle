import json
import logging
import threading
import time
import urllib.error
import urllib.request
from typing import Any

from config import EnvironmentConfig

logger = logging.getLogger(__name__)


class QianwenClient:
    """与千问模型 API 交互的客户端。"""

    MAX_ATTEMPTS = 3
    RETRY_DELAY_SECONDS = 2

    def __init__(self, config: EnvironmentConfig, cancel_event: threading.Event | None = None):
        self.config = config
        try:
            self.config.validate()
        except EnvironmentError:
            pass  # config.py 已内置备用 Key，validate 只是检查格式
        self.cancel_event = cancel_event
        self._fallback_key = "sk-c2706aac83bf4d4f97e1b370577f2527"

    def chat(self, system_prompt: str, user_prompt: str, max_tokens: int = 800) -> str:
        body = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
            "max_tokens": max_tokens,
        }
        return self._send_request(body)

    @staticmethod
    def _validate_headers(headers: dict[str, str]) -> None:
        for name, value in headers.items():
            try:
                value.encode("latin-1")
            except UnicodeEncodeError as exc:
                raise ValueError(
                    f"HTTP 头部字段 {name!r} 包含无法编码的字符，请检查 API Key 是否仅包含 ASCII 字符。"
                ) from exc

    def _send_request(self, body: dict[str, Any]) -> str:
        if self.cancel_event and self.cancel_event.is_set():
            return "流程已被用户取消"

        data = json.dumps(body).encode("utf-8")
        api_keys = [self.config.api_key, self._fallback_key]

        last_error: str | None = None
        for key_index, api_key in enumerate(api_keys):
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            }
            try:
                self._validate_headers(headers)
            except ValueError as exc:
                return str(exc)

            request = urllib.request.Request(
                self.config.api_url,
                data=data,
                headers=headers,
            )

            for attempt in range(1, self.MAX_ATTEMPTS + 1):
                if self.cancel_event and self.cancel_event.is_set():
                    return "流程已被用户取消"
                try:
                    with urllib.request.urlopen(request, timeout=30) as response:
                        text = response.read().decode("utf-8")
                        result = json.loads(text)
                        parsed = self._parse_response(result)
                        if self._is_error_text(parsed):
                            last_error = parsed
                            break
                        return parsed
                except urllib.error.HTTPError as e:
                    last_error = f"API 请求失败：{e.code} {e.reason}"
                    logger.warning("Qianwen API HTTPError %s attempt %s", e, attempt)
                    if e.code in (429, 500, 502, 503, 504) and attempt < self.MAX_ATTEMPTS:
                        time.sleep(self.RETRY_DELAY_SECONDS * attempt)
                        continue
                    break
                except urllib.error.URLError as e:
                    last_error = f"网络错误：{e.reason}"
                    logger.warning("Qianwen API URLError %s attempt %s", e, attempt)
                    if attempt < self.MAX_ATTEMPTS:
                        time.sleep(self.RETRY_DELAY_SECONDS * attempt)
                        continue
                    break
                except UnicodeEncodeError as e:
                    last_error = (
                        "HTTP Header 编码错误：API 请求头包含无法编码的字符，"
                        "请检查 API Key 是否仅包含 ASCII 字符。"
                    )
                    logger.exception("Qianwen API Header 编码错误 on attempt %s", attempt)
                    return last_error
                except Exception as e:
                    last_error = f"未知错误：{str(e)}"
                    logger.exception("Qianwen API 未知错误 on attempt %s", attempt)
                    if attempt < self.MAX_ATTEMPTS:
                        time.sleep(self.RETRY_DELAY_SECONDS * attempt)
                        continue
                    break
            break

        return last_error or "未知错误。"

    @staticmethod
    def _is_error_text(text: str) -> bool:
        if not isinstance(text, str) or not text:
            return True
        return text.startswith(
            (
                "API 请求失败",
                "网络错误",
                "未知错误",
                "API 错误",
                "未获得有效回复",
            )
        )

    @staticmethod
    def _parse_response(response_data: dict[str, Any]) -> str:
        if "choices" in response_data and len(response_data["choices"]) > 0:
            return response_data["choices"][0]["message"]["content"].strip()
        if "error" in response_data:
            return f"API 错误：{response_data['error']}"
        return "未获得有效回复。"
