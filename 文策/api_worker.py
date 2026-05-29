import logging
import os
import time

from PyQt6.QtCore import QThread, pyqtSignal
from openai import APIConnectionError, APIStatusError, OpenAI, RateLimitError

from local_model import generate_with_local_model
from utils import BASE_URL

logger = logging.getLogger(__name__)


class ApiWorker(QThread):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)
    stream_chunk = pyqtSignal(str)

    def __init__(self, api_key, model, messages, stream=False, temperature=0.7):
        super().__init__()
        self.api_key = api_key
        self.model = model
        self.messages = messages
        self.stream = stream
        self.temperature = temperature

    def run(self):
        retries = 2
        delay = 1.2
        for attempt in range(retries + 1):
            try:
                if not self.api_key:
                    raise ValueError(
                        "缺少 API Key，请在设置中输入或配置环境变量 GEMAI_API_KEY / OPENAI_API_KEY / DASHSCOPE_API_KEY。"
                    )
                client = OpenAI(api_key=self.api_key, base_url=BASE_URL)
                if self.stream:
                    response = client.chat.completions.create(
                        model=self.model, messages=self.messages,
                        stream=True, temperature=self.temperature)
                    full_reply = ""
                    for chunk in response:
                        if chunk.choices and chunk.choices[0].delta.content:
                            content = chunk.choices[0].delta.content
                            full_reply += content
                            self.stream_chunk.emit(content)
                    self.finished.emit(full_reply)
                else:
                    response = client.chat.completions.create(
                        model=self.model, messages=self.messages,
                        temperature=self.temperature)
                    if response.choices and response.choices[0].message.content:
                        self.finished.emit(response.choices[0].message.content)
                    else:
                        self.error.emit("API返回空响应")
                return
            except (ValueError, APIStatusError) as e:
                logger.error("API请求不可重试错误: %s", str(e))
                self.error.emit(str(e))
                return
            except (APIConnectionError, RateLimitError) as e:
                logger.warning("API请求重试 %s/%s: %s", attempt + 1, retries + 1, str(e))
                if attempt < retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
                self.error.emit(str(e))
                return
            except Exception as e:
                logger.warning("API请求未知异常 %s/%s: %s", attempt + 1, retries + 1, str(e))
                if attempt < retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
                logger.error("API请求最终失败: %s", str(e))
                self.error.emit(str(e))
                return


class LocalModelWorker(QThread):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, model_dir, prompt, temperature=0.7, top_p=0.9, max_new_tokens=256):
        super().__init__()
        self.model_dir = model_dir
        self.prompt = prompt
        self.temperature = temperature
        self.top_p = top_p
        self.max_new_tokens = max_new_tokens

    def run(self):
        try:
            if not self.model_dir or not os.path.isdir(self.model_dir):
                raise ValueError("无效的本地模型目录，请在设置中确认路径。")
            result = generate_with_local_model(
                self.model_dir,
                self.prompt,
                max_new_tokens=self.max_new_tokens,
                temperature=self.temperature,
                top_p=self.top_p,
            )
            self.finished.emit(result)
        except Exception as e:
            logger.error("本地模型生成失败: %s", str(e))
            self.error.emit(str(e))
