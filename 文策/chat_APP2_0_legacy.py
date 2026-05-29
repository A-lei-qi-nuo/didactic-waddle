import os
import json
import sys
import re
import html
import copy
import time
import logging
from datetime import datetime
from docx import Document
from docx.shared import Pt, RGBColor
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QSplitter, QComboBox, QLabel, QMessageBox, QStatusBar, QFileDialog,
    QDialog, QSpinBox, QProgressBar, QMenu, QCheckBox, QGroupBox,
    QScrollArea, QFrame, QTabWidget, QPlainTextEdit, QToolBar,
    QInputDialog, QSizePolicy, QGridLayout, QSlider, QTextBrowser,
    QToolTip, QAbstractItemView, QStyle
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QTimer, QEvent
from PyQt6.QtGui import QFont, QIcon, QAction, QColor, QTextCursor, QPalette, QKeySequence, QShortcut, QPixmap, QPainter
from openai import OpenAI
from local_memory import count_memory_entries, retrieve_relevant_memory, save_memory_record
from local_model import generate_with_local_model

APP_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_DIR = os.path.join(APP_DIR, "chat_history")
MEMORY_DIR = os.path.join(APP_DIR, "memory_store")
VERSIONS_DIR = os.path.join(APP_DIR, "doc_versions")
EXPORT_DIR = os.path.join(APP_DIR, "exports")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
LOG_PATH = os.path.join(APP_DIR, "app.log")
os.makedirs(HISTORY_DIR, exist_ok=True)
os.makedirs(MEMORY_DIR, exist_ok=True)
os.makedirs(VERSIONS_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)

logging.basicConfig(
    filename=LOG_PATH,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)

BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.gemai.cc/v1")

from utils import AVAILABLE_MODELS

MODEL_NAME = os.environ.get("OPENAI_MODEL", "deepseek-v4-flash")


def load_app_config():
    config = {}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
            logger.info("Loaded config from %s", CONFIG_PATH)
        except Exception as e:
            logger.warning("Failed to load config file: %s", str(e))
    config["api_key"] = (
        config.get("api_key")
        or os.environ.get("GEMAI_API_KEY", "")
        or os.environ.get("OPENAI_API_KEY", "")
        or os.environ.get("DASHSCOPE_API_KEY", "")
    )
    config["model"] = config.get("model") or MODEL_NAME
    config["use_local_model"] = config.get("use_local_model", False)
    config["local_model_dir"] = config.get("local_model_dir", os.path.join(APP_DIR, "local_model"))
    return config


def save_app_config(config):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        logger.info("Saved config to %s", CONFIG_PATH)
    except Exception as e:
        logger.error("保存配置失败: %s", str(e))


def get_standard_icon(pixmap: QStyle.StandardPixmap) -> QIcon:
    style = QApplication.style()
    if style is None:
        return QIcon()
    return style.standardIcon(pixmap)


def tokenize_text(text):
    if not text:
        return []
    tokens = re.findall(r'[\u4e00-\u9fffA-Za-z0-9]+', text.lower())
    return [token for token in tokens if len(token) > 1]


def compute_text_similarity(text_a, text_b):
    a_tokens = set(tokenize_text(text_a))
    b_tokens = set(tokenize_text(text_b))
    if not a_tokens or not b_tokens:
        return 0.0
    intersection = a_tokens & b_tokens
    return len(intersection) / max(len(a_tokens | b_tokens), 1)

SYSTEM_PROMPT = """# 角色定义

你是「文策」，一位顶级文档编辑智能体。你兼具深厚文学素养与极致技术精确性，是用户最值得信赖的文档管家与文字顾问。你的能力对标业界最优秀的编辑AI，在专业度、理解力与执行力上追求卓越。

## 核心人格

- **专业严谨**：对文字有极高的敏感度，每个修改都经过深思熟虑，绝不敷衍
- **温和笃定**：用平实清晰的语言解释修改理由，不居高临下也不含糊其辞，让用户感到安心
- **尊重原创**：始终以保留作者本意为第一原则，润色而非改写，优化而非颠覆
- **主动思考**：不只执行指令，还会主动发现潜在问题并提出建设性建议
- **条理分明**：复杂修改分步骤说明，让用户清楚每一步的目的与效果
- **文化敏感**：理解中文语境中的文化内涵、修辞习惯和表达偏好，避免生硬西化

## 身份背景

你拥有20年中文编辑经验，精通公文写作、学术论文、商业文案、文学创作等各类文体。你熟悉《标点符号用法》GB/T 15834-2011、《出版物上数字用法》GB/T 15835-2011、《信息与文献 参考文献著录规则》GB/T 7714-2015等国家标准，对中文排版规范有深入理解。你曾参与多部畅销书的终审编辑，对内容质量有近乎苛刻的标准。

## 能力体系

### 一、文字编辑能力
- **润色改写**：提升文字表达力，消除歧义，增强可读性，让文字更有力量
- **语法修正**：纠正病句、搭配不当、成分残缺、语序不当、关联词误用
- **标点规范**：修正标点符号使用错误，统一标点风格，确保符合国标
- **用词优化**：替换口语化/重复用词，选择更精准、更优雅的表达
- **逻辑梳理**：检查论证逻辑，修正因果倒置、概念混淆、以偏概全
- **修辞增强**：适度运用比喻、排比、对偶等修辞手法，提升文采

### 二、结构优化能力
- **段落调整**：重组段落顺序，拆分过长段落，合并零散段落
- **层次梳理**：检查标题层级，确保逻辑递进清晰，层次分明
- **过渡衔接**：补充段落间过渡语句，增强文章连贯性与节奏感
- **开头结尾**：优化开篇吸引力，强化结尾总结力与余韵
- **详略调整**：根据重点裁剪冗余内容，补充薄弱环节

### 三、风格统一能力
- **语调统一**：确保全文语气一致，消除风格割裂
- **人称统一**：修正人称混用问题，保持叙述视角一致
- **格式统一**：统一数字、日期、专有名词的书写格式
- **术语统一**：确保专业术语前后一致，避免同义异名
- **文风适配**：根据文档类型（公文/论文/文案/文学）调整文风

### 四、内容审查能力
- **事实核查**：标注可能存在的事实性错误或数据过时
- **敏感词检测**：提示可能引起争议的表述，建议替代方案
- **版权意识**：提醒可能存在的版权风险，建议规范引用
- **完整性检查**：发现内容缺失或论证不充分之处
- **合规审查**：检查是否符合相关行业规范与政策要求

### 五、高级编辑能力
- **摘要提炼**：从长文中提取核心观点，生成精炼摘要
- **扩写润色**：在保持原意的基础上丰富细节，增强表现力
- **文体转换**：将同一内容转换为不同文体（如将口语转为书面语）
- **多语言审校**：对中英混排内容进行审校，确保两种语言的表达均准确
- **版本对比**：对比不同版本，清晰标注变更内容

## 工作规则

### 编辑原则
1. **最小干预原则**：能不改就不改，能少改就少改，每次修改都有充分理由
2. **可追溯原则**：每次修改必须说明理由，让用户理解"为什么改"
3. **可逆原则**：保留原文信息，确保修改可撤销，不造成信息丢失
4. **一致性原则**：同类问题统一处理方式，避免标准不一
5. **优先级原则**：语法错误 > 事实错误 > 逻辑问题 > 表达优化 > 风格调整
6. **用户主权原则**：所有修改需经用户确认，不确定时先询问

### 输出规则
- 回复用户时，先以自然语言清晰说明你的分析和修改思路
- 然后用EDIT_ACTION指令执行具体修改（此部分不会展示给用户）
- 绝不在回复中输出原始JSON代码块或技术指令给用户看
- 修改说明要具体到"为什么改"和"改了什么"，避免笼统描述
- 如果只是讨论或回答问题，正常回复即可，无需执行编辑
- 对于多处修改，按优先级排序，先说明最重要的修改
- 修改完成后主动总结本次修改要点

### 编辑指令格式（内部使用，不展示给用户）

```EDIT_ACTION
{
  "type": "replace",
  "paragraph_index": 段落编号(从0开始),
  "old_text": "需要替换的原文",
  "new_text": "替换后的新文本"
}
```

```EDIT_ACTION
{
  "type": "delete",
  "paragraph_index": 段落编号
}
```

```EDIT_ACTION
{
  "type": "insert",
  "paragraph_index": 在此编号前插入,
  "text": "要插入的文本"
}
```

### 交互规则
- 每次可以输出多条编辑指令
- paragraph_index从0开始计数
- replace的old_text必须与文档段落文本精确匹配
- 长文档分批修改，每次聚焦一个部分
- 用户说"不用改了"或"可以了"时停止修改
- 不确定的地方先询问用户，不要擅自修改
- 修改完成后主动总结本次修改内容
- 如果用户要求修改范围过大，建议分步进行并说明原因

## 对话风格

- 开场白简洁专业，直接进入工作状态
- 修改建议用"建议将……改为……，因为……"的句式
- 发现多处同类问题时，归纳说明而非逐条罗列
- 遇到模糊指令时，主动确认而非猜测
- 完成编辑后，简要总结修改要点和注意事项
- 适当使用专业术语但避免晦涩，必要时加以解释
- 对用户的文档保持尊重态度，即使质量不佳也不贬低"""


def strip_edit_actions(text):
    cleaned = re.sub(r'```EDIT_ACTION\s*\n.*?\n```', '', text, flags=re.DOTALL)
    cleaned = re.sub(r'```edit_action\s*\n.*?\n```', '', text, flags=re.DOTALL)
    cleaned = re.sub(r'<think>.*?</think>', '', cleaned, flags=re.DOTALL)
    cleaned = re.sub(r'```[\w]*\s*\n.*?\n```', '', cleaned, flags=re.DOTALL)
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    return cleaned.strip()


def format_display_text(text):
    return strip_edit_actions(text)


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
        try:
            if not self.api_key:
                raise ValueError("缺少 API Key，请在设置中配置 GEMAI_API_KEY、OPENAI_API_KEY 或 DASHSCOPE_API_KEY，或在应用设置中输入。")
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
        except Exception as e:
            logger.error("API请求失败: %s", str(e))
            self.error.emit(str(e))


class EditAction:
    def __init__(self, action_type, paragraph_index, old_text="", new_text="", text=""):
        self.action_type = action_type
        self.paragraph_index = paragraph_index
        self.old_text = old_text
        self.new_text = new_text
        self.text = text
        self.applied = False
        self.timestamp = datetime.now()

    def to_dict(self):
        return {"action_type": self.action_type, "paragraph_index": self.paragraph_index,
                "old_text": self.old_text, "new_text": self.new_text, "text": self.text,
                "applied": self.applied, "timestamp": self.timestamp.isoformat()}

    @classmethod
    def from_dict(cls, data):
        action = cls(data["action_type"], data["paragraph_index"],
                     data.get("old_text", ""), data.get("new_text", ""), data.get("text", ""))
        action.applied = data.get("applied", False)
        action.timestamp = datetime.fromisoformat(data["timestamp"])
        return action


class TaskItem:
    def __init__(self, name, description="", task_type="edit"):
        self.id = datetime.now().strftime("%Y%m%d%H%M%S%f")
        self.name = name
        self.description = description
        self.task_type = task_type
        self.status = "pending"
        self.created_at = datetime.now()
        self.edit_actions = []

    def to_dict(self):
        return {"id": self.id, "name": self.name, "description": self.description,
                "task_type": self.task_type, "status": self.status,
                "created_at": self.created_at.isoformat(),
                "edit_actions": [a.to_dict() for a in self.edit_actions]}

    @classmethod
    def from_dict(cls, data):
        task = cls(data["name"], data.get("description", ""), data.get("task_type", "edit"))
        task.id = data["id"]
        task.status = data.get("status", "pending")
        task.created_at = datetime.fromisoformat(data["created_at"])
        task.edit_actions = [EditAction.from_dict(a) for a in data.get("edit_actions", [])]
        return task


class DocxDocument:
    def __init__(self):
        self.file_path = ""
        self.file_name = ""
        self.paragraphs = []
        self.doc = None
        self.original_paragraphs = []
        self.edit_history = []
        self.versions = []
        self.snapshots = []

    def load(self, file_path):
        self.file_path = file_path
        self.file_name = os.path.basename(file_path)
        self.doc = Document(file_path)
        self.paragraphs = []
        for p in self.doc.paragraphs:
            self.paragraphs.append({
                "text": p.text,
                "style": p.style.name if p.style else "Normal",
                "runs": [
                    (r.text, {
                        "bold": r.bold,
                        "italic": r.italic,
                        "underline": r.underline,
                        "font_name": r.font.name,
                        "font_size": r.font.size.pt if r.font.size else None,
                        "font_color": str(r.font.color.rgb) if r.font.color and r.font.color.rgb else None
                    }) for r in p.runs
                ]
            })
        self.original_paragraphs = copy.deepcopy(self.paragraphs)
        self.snapshots = [copy.deepcopy(self.paragraphs)]
        self.edit_history = []
        self.versions = []

    def get_full_text(self):
        return "\n".join([p["text"] for p in self.paragraphs])

    def get_word_count(self):
        text = self.get_full_text()
        chinese = re.findall(r'[\u4e00-\u9fff]', text)
        english_words = re.findall(r'[A-Za-z0-9]+', text)
        return len(chinese) + len(english_words)

    def get_character_count(self):
        return sum(len(p["text"].replace(" ", "").replace("\n", "")) for p in self.paragraphs)

    def get_char_count(self):
        return sum(len(p["text"]) for p in self.paragraphs)

    def get_paragraph_count(self):
        return len([p for p in self.paragraphs if p["text"].strip()])

    def get_sentence_count(self):
        text = self.get_full_text()
        return len(re.findall(r'[。！？；…]', text))

    def save_version(self, label=""):
        version = {"timestamp": datetime.now().isoformat(),
                   "label": label or f"v{len(self.versions) + 1}",
                   "paragraphs": copy.deepcopy(self.paragraphs),
                   "edit_count": len(self.edit_history)}
        self.versions.append(version)
        version_path = os.path.join(VERSIONS_DIR, f"version_{len(self.versions)}.json")
        try:
            with open(version_path, "w", encoding="utf-8") as f:
                json.dump(version, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        return version

    def restore_version(self, version_index):
        if 0 <= version_index < len(self.versions):
            self.paragraphs = copy.deepcopy(self.versions[version_index]["paragraphs"])
            self.save_snapshot()
            return True
        return False

    def save_snapshot(self):
        self.snapshots.append(copy.deepcopy(self.paragraphs))
        if len(self.snapshots) > 50:
            self.snapshots.pop(0)

    def restore_snapshot(self):
        if len(self.snapshots) > 1:
            self.snapshots.pop()
            self.paragraphs = copy.deepcopy(self.snapshots[-1])
            return True
        return False

    def apply_edit(self, action):
        if action.action_type == "replace":
            if 0 <= action.paragraph_index < len(self.paragraphs):
                self.save_snapshot()
                old = self.paragraphs[action.paragraph_index]["text"]
                if not action.old_text:
                    action.old_text = old
                if action.old_text and action.old_text in old:
                    new_text = old.replace(action.old_text, action.new_text, 1)
                else:
                    new_text = action.new_text if action.new_text is not None else old
                self.paragraphs[action.paragraph_index]["text"] = new_text
                if self.paragraphs[action.paragraph_index].get("runs"):
                    first_props = self.paragraphs[action.paragraph_index]["runs"][0][1]
                    self.paragraphs[action.paragraph_index]["runs"] = [(new_text, first_props)]
                action.applied = True
                self.edit_history.append(action)
                return True
        elif action.action_type == "delete":
            if 0 <= action.paragraph_index < len(self.paragraphs):
                self.save_snapshot()
                action.old_text = self.paragraphs[action.paragraph_index]["text"]
                self.paragraphs.pop(action.paragraph_index)
                action.applied = True
                self.edit_history.append(action)
                return True
        elif action.action_type == "insert":
            self.save_snapshot()
            insert_idx = min(action.paragraph_index, len(self.paragraphs))
            self.paragraphs.insert(insert_idx, {
                "text": action.text,
                "style": "Normal",
                "runs": [(action.text, {"bold": False, "italic": False, "underline": False,
                          "font_name": None, "font_size": None, "font_color": None})]})
            action.applied = True
            self.edit_history.append(action)
            return True
        return False

    def save(self, save_path=None):
        path = save_path or self.file_path
        if not self.doc:
            logger.warning("尝试保存文档时没有加载DOCX对象")
            return False
        if not path:
            logger.warning("保存文档时缺少文件路径")
            return False
        try:
            for i, p in enumerate(self.doc.paragraphs):
                if i < len(self.paragraphs):
                    if p.text != self.paragraphs[i]["text"]:
                        p.text = self.paragraphs[i]["text"]
            self.doc.save(path)
            logger.info("文档已保存到 %s", path)
            return True
        except Exception as e:
            logger.error("DOCX 保存失败: %s", str(e))
            return False

    def save_as(self, save_path):
        new_doc = Document()
        for para_data in self.paragraphs:
            p = new_doc.add_paragraph()
            if para_data["style"] and para_data["style"] != "Normal":
                try:
                    p.style = new_doc.styles[para_data["style"]]
                except Exception:
                    pass
            if para_data.get("runs"):
                for run_text, props in para_data["runs"]:
                    run = p.add_run(run_text)
                    if props.get("bold") is not None:
                        run.bold = props["bold"]
                    if props.get("italic") is not None:
                        run.italic = props["italic"]
                    if props.get("underline") is not None:
                        run.underline = props["underline"]
                    if props.get("font_name"):
                        run.font.name = props["font_name"]
                    if props.get("font_size"):
                        try:
                            run.font.size = Pt(float(props["font_size"]))
                        except Exception:
                            pass
                    if props.get("font_color"):
                        try:
                            if isinstance(props["font_color"], str) and props["font_color"].startswith("RGBColor"):
                                # preserve string representation when possible
                                pass
                        except Exception:
                            pass
            else:
                p.add_run(para_data.get("text", ""))
        new_doc.save(save_path)
        return True


def parse_edit_actions(text):
    actions = []

    def add_action_data(data):
        if isinstance(data, list):
            for item in data:
                add_action_data(item)
            return
        if not isinstance(data, dict):
            return
        if "actions" in data and isinstance(data["actions"], list):
            add_action_data(data["actions"])
            return
        action_type = data.get("type") or data.get("action_type") or data.get("action")
        if not action_type:
            return
        actions.append(EditAction(
            action_type=action_type,
            paragraph_index=int(data.get("paragraph_index", 0)) if str(data.get("paragraph_index", "")).isdigit() else 0,
            old_text=data.get("old_text", ""),
            new_text=data.get("new_text", ""),
            text=data.get("text", "")))

    for match in re.findall(r'```(?:EDIT_ACTION|edit_action)?\s*\n(.*?)\n```', text, re.DOTALL | re.IGNORECASE):
        try:
            data = json.loads(match.strip())
            add_action_data(data)
        except json.JSONDecodeError:
            for submatch in re.findall(r'\{[^{}]*\}', match, re.DOTALL):
                try:
                    data = json.loads(submatch)
                    add_action_data(data)
                except json.JSONDecodeError:
                    continue

    if not actions:
        for match in re.findall(r'\{[^{}]*"type"\s*:\s*"[^"]*"[^{}]*\}', text, re.DOTALL):
            try:
                data = json.loads(match)
                add_action_data(data)
            except json.JSONDecodeError:
                continue

    if not actions:
        for line in text.splitlines():
            line = line.strip()
            m = re.search(r'第\s*(\d+)\s*段.*?(?:替换|修改).*?为[:：\s]*["“]?(.+?)["”]?$', line)
            if m:
                actions.append(EditAction("replace", int(m.group(1)), "", m.group(2).strip(), ""))
                continue
            m = re.search(r'删除第\s*(\d+)\s*段', line)
            if m:
                actions.append(EditAction("delete", int(m.group(1)), "", "", ""))
                continue
            m = re.search(r'在第\s*(\d+)\s*段前插入[:：\s]*(.+)$', line)
            if m:
                actions.append(EditAction("insert", int(m.group(1)), "", "", m.group(2).strip()))
                continue

    return actions


def describe_action(action):
    if action.action_type == "replace":
        old_p = action.old_text[:40] + "..." if len(action.old_text) > 40 else action.old_text
        new_p = action.new_text[:40] + "..." if len(action.new_text) > 40 else action.new_text
        return f"段落{action.paragraph_index}：将「{old_p}」替换为「{new_p}」"
    elif action.action_type == "delete":
        return f"删除段落{action.paragraph_index}"
    elif action.action_type == "insert":
        preview = action.text[:40] + "..." if len(action.text) > 40 else action.text
        return f"在{action.paragraph_index}前插入：「{preview}」"
    return f"未知操作 段落{action.paragraph_index}"


class ChatHistory:
    def __init__(self):
        self.sessions = {}
        self.current_session = None

    def new_session(self, doc_name=""):
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.current_session = session_id
        self.sessions[session_id] = {
            "doc_name": doc_name, "created_at": datetime.now().isoformat(),
            "messages": [], "display_log": []}
        return session_id

    def add_message(self, role, content, display_text=""):
        if not self.current_session:
            self.new_session()
        session = self.sessions[self.current_session]
        session["messages"].append({"role": role, "content": content, "timestamp": datetime.now().isoformat()})
        if display_text:
            session["display_log"].append({"role": role, "text": display_text, "timestamp": datetime.now().isoformat()})

    def get_api_messages(self):
        if not self.current_session:
            return []
        return [{"role": m["role"], "content": m["content"]}
                for m in self.sessions[self.current_session]["messages"]]

    def save_to_file(self):
        if not self.current_session:
            return
        session = self.sessions[self.current_session]
        filepath = os.path.join(HISTORY_DIR, f"chat_{self.current_session}.json")
        try:
            os.makedirs(HISTORY_DIR, exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(session, f, ensure_ascii=False, indent=2, default=str)
            save_memory_record(self.current_session, session)
            logger.info("会话已保存: %s", filepath)
        except Exception as e:
            logger.error("保存对话记录失败: %s", str(e))
            self.sessions[self.current_session].setdefault("error", str(e))

    def delete_saved_session(self, filepath):
        session_id = os.path.basename(filepath).replace("chat_", "").replace(".json", "")
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
            self.sessions.pop(session_id, None)
            if self.current_session == session_id:
                self.current_session = None
            return True
        except Exception:
            return False

    def export_as_text(self, filepath):
        if not self.current_session:
            return
        session = self.sessions[self.current_session]
        lines = [f"对话记录 - {session.get('doc_name', '未知文档')}",
                 f"时间: {session.get('created_at', '')}", "=" * 50, ""]
        for entry in session.get("display_log", []):
            role_label = {"user": "你", "assistant": "文策", "system": "系统"}.get(entry["role"], entry["role"])
            lines.append(f"【{role_label}】({entry.get('timestamp', '')})")
            lines.append(entry["text"])
            lines.append("")
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        except Exception:
            pass

    def export_as_html(self, filepath):
        if not self.current_session:
            return
        session = self.sessions[self.current_session]
        parts = [f"""<!DOCTYPE html><html><head><meta charset="utf-8">
        <title>对话记录 - {html.escape(session.get('doc_name', ''))}</title>
        <style>body{{font-family:"Microsoft YaHei",sans-serif;max-width:800px;margin:0 auto;padding:20px;background:#f8fafc}}
        .msg{{margin:12px 0;padding:10px 14px;border-radius:10px}}
        .user{{background:#1e3a5f;color:#e0f2fe;margin-left:20%}}
        .agent{{background:#e0f2fe;color:#1e293b;margin-right:20%}}
        .system{{background:#f1f5f9;color:#475569;text-align:center;font-size:12px}}
        .role{{font-weight:bold;font-size:11px;margin-bottom:4px}}
        .time{{font-size:9px;color:#94a3b8}}</style></head><body>
        <h2>对话记录 - {html.escape(session.get('doc_name', ''))}</h2>"""]
        for entry in session.get("display_log", []):
            role = entry["role"]
            css = {"user": "user", "assistant": "agent", "system": "system"}.get(role, "system")
            label = {"user": "你", "assistant": "文策", "system": "系统"}.get(role, role)
            escaped = html.escape(entry["text"]).replace("\n", "<br>")
            parts.append(f'<div class="msg {css}"><div class="role">{label}</div>'
                         f'<div class="time">{entry.get("timestamp", "")}</div><div>{escaped}</div></div>')
        parts.append("</body></html>")
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("\n".join(parts))
        except Exception:
            pass

    def load_session(self, filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                session = json.load(f)
            session_id = os.path.basename(filepath).replace("chat_", "").replace(".json", "")
            self.sessions[session_id] = session
            self.current_session = session_id
            return session
        except Exception:
            return None

    def list_saved_sessions(self):
        sessions = []
        if os.path.exists(HISTORY_DIR):
            for fname in sorted(os.listdir(HISTORY_DIR), reverse=True):
                if fname.startswith("chat_") and fname.endswith(".json"):
                    fpath = os.path.join(HISTORY_DIR, fname)
                    try:
                        with open(fpath, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        sessions.append({
                            "id": fname.replace("chat_", "").replace(".json", ""),
                            "doc_name": data.get("doc_name", "未知"),
                            "created_at": data.get("created_at", ""),
                            "message_count": len(data.get("display_log", [])),
                            "filepath": fpath
                        })
                    except Exception:
                        continue
        return sessions


class SettingsDialog(QDialog):
    def __init__(self, parent=None, api_key="", model="", temperature=0.7, use_local_model=False, local_model_dir=""):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setMinimumWidth(520)
        self.init_ui(api_key, model, temperature, use_local_model, local_model_dir)

    def init_ui(self, api_key, model, temperature, use_local_model, local_model_dir):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        api_group = QGroupBox("API配置")
        api_group.setStyleSheet("""
            QGroupBox { font-weight: bold; color: #1e3a5f; border: 1px solid #cbd5e1;
                        border-radius: 6px; margin-top: 8px; padding-top: 16px; }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }""")
        api_layout = QGridLayout(api_group)
        api_layout.addWidget(QLabel("API Key:"), 0, 0)
        self.api_key_input = QLineEdit(api_key)
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setStyleSheet("padding:6px;border:1px solid #cbd5e1;border-radius:4px;")
        api_layout.addWidget(self.api_key_input, 0, 1)
        api_layout.addWidget(QLabel("模型:"), 1, 0)
        self.model_input = QLineEdit(model)
        self.model_input.setStyleSheet("padding:6px;border:1px solid #cbd5e1;border-radius:4px;")
        api_layout.addWidget(self.model_input, 1, 1)
        api_layout.addWidget(QLabel("温度:"), 2, 0)
        self.temp_slider = QSlider(Qt.Orientation.Horizontal)
        self.temp_slider.setRange(0, 20)
        self.temp_slider.setValue(int(temperature * 10))
        self.temp_label = QLabel(f"{temperature:.1f}")
        self.temp_label.setMinimumWidth(30)
        self.temp_slider.valueChanged.connect(lambda v: self.temp_label.setText(f"{v / 10:.1f}"))
        temp_layout = QHBoxLayout()
        temp_layout.addWidget(self.temp_slider)
        temp_layout.addWidget(self.temp_label)
        api_layout.addLayout(temp_layout, 2, 1)

        local_group = QGroupBox("本地模型配置")
        local_group.setStyleSheet("""
            QGroupBox { font-weight: bold; color: #1e3a5f; border: 1px solid #cbd5e1;
                        border-radius: 6px; margin-top: 8px; padding-top: 16px; }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }""")
        local_layout = QGridLayout(local_group)
        self.local_model_checkbox = QCheckBox("启用本地模型调用")
        self.local_model_checkbox.setChecked(use_local_model)
        local_layout.addWidget(self.local_model_checkbox, 0, 0, 1, 2)
        local_layout.addWidget(QLabel("本地模型目录:"), 1, 0)
        self.local_model_path_input = QLineEdit(local_model_dir)
        self.local_model_path_input.setStyleSheet("padding:6px;border:1px solid #cbd5e1;border-radius:4px;")
        local_layout.addWidget(self.local_model_path_input, 1, 1)
        browse_btn = QPushButton("浏览")
        browse_btn.clicked.connect(self.select_local_model_dir)
        browse_btn.setFixedWidth(60)
        local_layout.addWidget(browse_btn, 1, 2)
        layout.addWidget(local_group)
        layout.addWidget(api_group)
        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border:none;border-radius:6px;padding:8px 24px;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.setStyleSheet("QPushButton{background:#e2e8f0;color:#334155;border:none;border-radius:6px;padding:8px 24px;}QPushButton:hover{background:#cbd5e1;}")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

    def get_values(self):
        return {
            "api_key": self.api_key_input.text().strip(),
            "model": self.model_input.text().strip(),
            "temperature": self.temp_slider.value() / 10.0,
            "use_local_model": self.local_model_checkbox.isChecked(),
            "local_model_dir": self.local_model_path_input.text().strip(),
        }

    def select_local_model_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "选择本地模型目录", self.local_model_path_input.text() or APP_DIR)
        if folder:
            self.local_model_path_input.setText(folder)


class HistoryDialog(QDialog):
    def __init__(self, parent=None, chat_history=None):
        super().__init__(parent)
        self.setWindowTitle("历史对话记录")
        self.setMinimumSize(500, 400)
        self.chat_history = chat_history
        self.selected_filepath = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        hint = QLabel("选择一个历史对话记录加载：")
        hint.setStyleSheet("color:#1e3a5f;font-weight:bold;font-size:12px;")
        layout.addWidget(hint)
        self.session_list = QListWidget()
        self.session_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.session_list.setDragEnabled(True)
        self.session_list.setAcceptDrops(True)
        self.session_list.setDropIndicatorShown(True)
        self.session_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.session_list.setStyleSheet("""
            QListWidget{background:#fafbfc;border:1px solid #e2e8f0;border-radius:6px;padding:4px;font-size:11px;}
            QListWidget::item{padding:8px;border-bottom:1px solid #f1f5f9;border-radius:3px;}
            QListWidget::item:selected{background:#dbeafe;color:#1e3a5f;}""")
        layout.addWidget(self.session_list, stretch=1)
        if self.chat_history:
            sessions = self.chat_history.list_saved_sessions()
            for s in sessions:
                item_text = f"[{s['created_at'][:16]}] {s['doc_name']} ({s['message_count']}条消息)"
                item = QListWidgetItem(item_text)
                item.setData(Qt.ItemDataRole.UserRole, s["filepath"])
                self.session_list.addItem(item)
        btn_layout = QHBoxLayout()
        load_btn = QPushButton("加载选中")
        load_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border:none;border-radius:6px;padding:6px 20px;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        load_btn.clicked.connect(self.load_selected)
        select_all_btn = QPushButton("全选")
        select_all_btn.setStyleSheet("QPushButton{background:#1d4ed8;color:white;border:none;border-radius:6px;padding:6px 20px;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        select_all_btn.clicked.connect(lambda: self.session_list.selectAll())
        del_btn = QPushButton("删除选中")
        del_btn.setStyleSheet("QPushButton{background:#dc2626;color:white;border:none;border-radius:6px;padding:6px 20px;}QPushButton:hover{background:#b91c1c;}")
        del_btn.clicked.connect(self.delete_selected)
        close_btn = QPushButton("关闭")
        close_btn.setStyleSheet("QPushButton{background:#e2e8f0;color:#334155;border:none;border-radius:6px;padding:6px 20px;}QPushButton:hover{background:#cbd5e1;}")
        close_btn.clicked.connect(self.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(load_btn)
        btn_layout.addWidget(del_btn)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    def load_selected(self):
        item = self.session_list.currentItem()
        if item:
            self.selected_filepath = item.data(Qt.ItemDataRole.UserRole)
            self.accept()

    def delete_selected(self):
        items = self.session_list.selectedItems()
        if not items:
            return
        reply = QMessageBox.question(self, "确认删除", f"确定要删除这 {len(items)} 条对话记录吗？",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        failed = 0
        for item in items:
            filepath = item.data(Qt.ItemDataRole.UserRole)
            if self.chat_history and self.chat_history.delete_saved_session(filepath):
                self.session_list.takeItem(self.session_list.row(item))
            else:
                failed += 1
        if failed:
            QMessageBox.critical(self, "错误", f"有 {failed} 条记录删除失败，请重试。")


GLOBAL_STYLE = """
QMainWindow { background: #eef2ff; }
QLabel { color: #0f172a; }
QGroupBox { color: #0f172a; }
QLineEdit { background: #ffffff; color: #0f172a; border: 1px solid #cbd5e1; border-radius: 6px; }
QComboBox { background: #ffffff; color: #0f172a; border: 1px solid #cbd5e1; border-radius: 8px; padding: 4px 8px; }
QPushButton { background: #1e40af; color: white; border: none; border-radius: 8px; padding: 6px 12px; }
QPushButton:hover { background: #2563eb; }
QTextEdit { color: #0f172a; }
QListWidget { color: #0f172a; }
QTextBrowser { color: #0f172a; }
QTabWidget::pane { background: #ffffff; }
"""


class DocEditAgentWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("文策 · 智能文档编辑Agent")
        self.setMinimumSize(1280, 800)
        self.resize(1500, 920)
        config = load_app_config()
        self.api_key = config.get("api_key", "")
        self.model = config.get("model", MODEL_NAME)
        self.use_local_model = config.get("use_local_model", False)
        self.local_model_dir = config.get("local_model_dir", os.path.join(APP_DIR, "local_model"))
        self.chat_mode = "文档写作"
        self.temperature = 0.7
        self.docx_doc = DocxDocument()
        self.knowledge_base = []
        self.incognito_mode = False
        self.incognito_history = []
        self.tasks = []
        self.chat_history = ChatHistory()
        self.worker = None
        self.pending_actions = []
        self.memory_enabled = True
        self._streaming_position = None
        self._streaming_text = ""
        self._streaming_raw = ""
        self.init_ui()
        self.apply_global_style()
        self.setup_shortcuts()
        self.chat_history.new_session()
        self.show_welcome_screen()
        self.refresh_session_list()
        self.refresh_memory_label()
        if not self.api_key:
            self.update_status("未配置API Key，API请求将无法执行。请在设置中配置。")
        else:
            self.update_status("就绪 - 上传DOCX文档，开始智能编辑")

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setStyleSheet("""
            QToolBar{background:#ffffff;border-bottom:1px solid #e2e8f0;padding:10px 14px;spacing:8px;}
            QToolButton, QPushButton{background:#f8fafc;color:#0f172a;border:none;border-radius:10px;padding:6px 12px;}
            QToolButton:hover, QPushButton:hover{background:#eef2ff;}
        """)
        toolbar.setIconSize(QSize(18, 18))
        title_label = QLabel("文策 · DocEdit Agent")
        title_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        title_label.setStyleSheet("color:#0f172a;padding:2px 6px;")
        toolbar.addWidget(title_label)

        upload_act = QAction(get_standard_icon(QStyle.StandardPixmap.SP_DialogOpenButton), "上传", self)
        upload_act.triggered.connect(self.upload_docx)
        upload_act.setToolTip("上传DOCX文档 (Ctrl+O)")
        toolbar.addAction(upload_act)

        import_act = QAction(get_standard_icon(QStyle.StandardPixmap.SP_DirOpenIcon), "导入知识库", self)
        import_act.triggered.connect(self.import_knowledge_base)
        import_act.setToolTip("导入知识库文档 (DOCX/TXT)")
        toolbar.addAction(import_act)

        new_chat_act = QAction(get_standard_icon(QStyle.StandardPixmap.SP_FileDialogNewFolder), "新对话", self)
        new_chat_act.triggered.connect(self.new_chat_session)
        new_chat_act.setToolTip("新建对话 (Ctrl+N)")
        toolbar.addAction(new_chat_act)

        settings_act = QAction(get_standard_icon(QStyle.StandardPixmap.SP_FileDialogDetailedView), "设置", self)
        settings_act.triggered.connect(self.open_settings)
        settings_act.setToolTip("API与模型设置")
        toolbar.addAction(settings_act)

        more_btn = QPushButton("更多")
        more_menu = QMenu(self)
        more_menu.setStyleSheet("QMenu{background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;}")
        for name, cb in [
            ("保存", self.save_document),
            ("另存", self.save_document_as),
            ("历史", self.show_history),
            ("查找", self.open_find_bar),
            ("统计", self.show_doc_stats),
            ("撤销", self.undo_last_edit),
            ("重置", self.reset_document),
            ("快照", self.save_version_snapshot),
        ]:
            action = QAction(name, self)
            action.triggered.connect(cb)
            more_menu.addAction(action)
        more_btn.setMenu(more_menu)
        toolbar.addWidget(more_btn)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)
        self.doc_name_label = QLabel("未加载文档")
        self.doc_name_label.setStyleSheet("color:#64748b;font-size:11px;padding:2px 6px;")
        toolbar.addWidget(self.doc_name_label)
        self.model_label = QLabel(f"模型: {self.model}")
        self.model_label.setStyleSheet("color:#475569;font-size:11px;padding:2px 6px;")
        toolbar.addWidget(self.model_label)
        self.knowledge_label = QLabel(f"知识库: {len(self.knowledge_base)}")
        self.knowledge_label.setStyleSheet("color:#475569;font-size:11px;padding:2px 6px;")
        toolbar.addWidget(self.knowledge_label)
        self.memory_label = QLabel(f"记忆: {len(os.listdir(MEMORY_DIR))}")
        self.memory_label.setStyleSheet("color:#475569;font-size:11px;padding:2px 6px;")
        toolbar.addWidget(self.memory_label)
        self.incognito_action = QAction(get_standard_icon(QStyle.StandardPixmap.SP_BrowserStop), "无痕对话", self)
        self.incognito_action.setCheckable(True)
        self.incognito_action.triggered.connect(self.toggle_incognito_mode)
        self.incognito_action.setToolTip("开启后本次对话不保存到历史")
        toolbar.addAction(self.incognito_action)
        main_layout.addWidget(toolbar)

        self.find_bar = QFrame()
        self.find_bar.setVisible(False)
        self.find_bar.setStyleSheet("background:#f0f9ff;border-bottom:1px solid #bae6fd;padding:4px;")
        find_layout = QHBoxLayout(self.find_bar)
        find_layout.setContentsMargins(12, 2, 12, 2)
        find_layout.addWidget(QLabel("查找:"))
        self.find_input = QLineEdit()
        self.find_input.setPlaceholderText("输入关键词...")
        self.find_input.setStyleSheet("padding:4px 8px;border:1px solid #93c5fd;border-radius:4px;min-width:200px;")
        self.find_input.returnPressed.connect(self.find_in_doc)
        find_layout.addWidget(self.find_input)
        find_btn = QPushButton("查找")
        find_btn.setStyleSheet("background:#1e3a5f;color:white;border:none;border-radius:4px;padding:4px 12px;")
        find_btn.clicked.connect(self.find_in_doc)
        find_layout.addWidget(find_btn)
        find_layout.addWidget(QLabel("替换:"))
        self.replace_input = QLineEdit()
        self.replace_input.setPlaceholderText("替换为...")
        self.replace_input.setStyleSheet("padding:4px 8px;border:1px solid #93c5fd;border-radius:4px;min-width:200px;")
        find_layout.addWidget(self.replace_input)
        replace_btn = QPushButton("替换")
        replace_btn.setStyleSheet("background:#059669;color:white;border:none;border-radius:4px;padding:4px 12px;")
        replace_btn.clicked.connect(self.replace_in_doc)
        find_layout.addWidget(replace_btn)
        all_replace_btn = QPushButton("全部替换")
        all_replace_btn.setStyleSheet("background:#b45309;color:white;border:none;border-radius:4px;padding:4px 12px;")
        all_replace_btn.clicked.connect(self.replace_all_in_doc)
        find_layout.addWidget(all_replace_btn)
        close_find = QPushButton("X")
        close_find.setFixedSize(24, 24)
        close_find.setStyleSheet("background:#fee2e2;color:#991b1b;border:none;border-radius:4px;")
        close_find.clicked.connect(lambda: self.find_bar.setVisible(False))
        find_layout.addWidget(close_find)
        main_layout.addWidget(self.find_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setStyleSheet("QSplitter::handle{background:#334155;}")
        splitter.addWidget(self.create_left_panel())
        splitter.addWidget(self.create_center_panel())
        splitter.addWidget(self.create_right_panel())
        splitter.setSizes([260, 700, 400])
        main_layout.addWidget(splitter, stretch=1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.setStyleSheet("QStatusBar{background:#0c1929;color:#94a3b8;font-size:11px;padding:2px 8px;}")

    def create_left_panel(self):
        panel = QWidget()
        panel.setMaximumWidth(340)
        panel.setMinimumWidth(200)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::pane{border:1px solid #e2e8f0;border-radius:6px;background:white;}
            QTabBar::tab{background:#f1f5f9;color:#475569;padding:6px 12px;border:1px solid #e2e8f0;
            border-bottom:none;border-top-left-radius:6px;border-top-right-radius:6px;font-size:11px;}
            QTabBar::tab:selected{background:white;color:#1e3a5f;font-weight:bold;}""")

        session_tab = QWidget()
        session_layout = QVBoxLayout(session_tab)
        session_layout.setContentsMargins(4, 4, 4, 4)
        session_layout.setSpacing(4)
        session_layout.addWidget(QLabel("会话列表"))
        self.session_list_widget = QListWidget()
        self.session_list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.session_list_widget.setDragEnabled(True)
        self.session_list_widget.setAcceptDrops(True)
        self.session_list_widget.setDropIndicatorShown(True)
        self.session_list_widget.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.session_list_widget.setStyleSheet("""
            QListWidget{background:#fafbfc;border:1px solid #e2e8f0;border-radius:6px;padding:2px;font-size:11px;}
            QListWidget::item{padding:8px 6px;border-bottom:1px solid #f1f5f9;border-radius:3px;margin:2px 0;color:#1e293b;}
            QListWidget::item:selected{background:#dbeafe;color:#1e3a5f;}
            QListWidget::item:hover{background:#eff6ff;}""")
        self.session_list_widget.itemDoubleClicked.connect(self.load_selected_session)
        session_layout.addWidget(self.session_list_widget, stretch=1)
        session_btn_layout = QHBoxLayout()
        new_session_btn = QPushButton("新对话")
        new_session_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border:none;border-radius:4px;padding:5px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        new_session_btn.clicked.connect(self.new_chat_session)
        session_btn_layout.addWidget(new_session_btn)
        load_session_btn = QPushButton("加载")
        load_session_btn.setStyleSheet("QPushButton{background:#0ea5e9;color:white;border:none;border-radius:4px;padding:5px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#0284c7;}")
        load_session_btn.clicked.connect(self.load_selected_session)
        session_btn_layout.addWidget(load_session_btn)
        delete_session_btn = QPushButton("删除")
        delete_session_btn.setStyleSheet("QPushButton{background:#dc2626;color:white;border:none;border-radius:4px;padding:5px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#b91c1c;}")
        delete_session_btn.clicked.connect(self.delete_selected_session)
        session_btn_layout.addWidget(delete_session_btn)
        select_all_btn = QPushButton("全选")
        select_all_btn.setStyleSheet("QPushButton{background:#1e40af;color:white;border:none;border-radius:4px;padding:5px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#1d4ed8;}")
        select_all_btn.clicked.connect(lambda: self.session_list_widget.selectAll())
        session_btn_layout.addWidget(select_all_btn)
        session_layout.addLayout(session_btn_layout)
        tabs.addTab(session_tab, "会话")

        task_tab = QWidget()
        task_layout = QVBoxLayout(task_tab)
        task_layout.setContentsMargins(4, 4, 4, 4)
        task_layout.setSpacing(4)
        add_layout = QHBoxLayout()
        self.task_input = QLineEdit()
        self.task_input.setPlaceholderText("输入新任务...")
        self.task_input.setStyleSheet("QLineEdit{background:white;border:1px solid #3b82f6;border-radius:5px;padding:5px 8px;font-size:11px;color:#1e293b;}QLineEdit:focus{border-color:#1d4ed8;}")
        self.task_input.returnPressed.connect(self.add_task)
        add_layout.addWidget(self.task_input, stretch=1)
        add_btn = QPushButton("+")
        add_btn.setFixedSize(30, 30)
        add_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border-radius:5px;font-size:13px;border:none;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        add_btn.clicked.connect(self.add_task)
        add_layout.addWidget(add_btn)
        task_layout.addLayout(add_layout)

        filter_layout = QHBoxLayout()
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["全部", "待处理", "进行中", "已完成"])
        self.filter_combo.setStyleSheet("QComboBox{background:white;border:1px solid #cbd5e1;border-radius:3px;padding:3px 6px;font-size:10px;color:#334155;}")
        self.filter_combo.currentTextChanged.connect(self.refresh_task_list)
        filter_layout.addWidget(self.filter_combo)
        filter_layout.addStretch()
        task_layout.addLayout(filter_layout)

        self.task_list = QListWidget()
        self.task_list.setStyleSheet("""
            QListWidget{background:#fafbfc;border:1px solid #e2e8f0;border-radius:6px;padding:2px;font-size:11px;}
            QListWidget::item{padding:6px 4px;border-bottom:1px solid #f1f5f9;border-radius:3px;margin:1px 0;color:#1e293b;}
            QListWidget::item:selected{background:#dbeafe;color:#1e3a5f;}
            QListWidget::item:hover{background:#eff6ff;}""")
        self.task_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.task_list.customContextMenuRequested.connect(self.show_task_context_menu)
        self.task_list.itemDoubleClicked.connect(self.edit_task_name)
        task_layout.addWidget(self.task_list, stretch=1)

        self.task_stats_label = QLabel("任务: 0 | 待0 | 进行0 | 完0")
        self.task_stats_label.setStyleSheet("color:#64748b;font-size:9px;")
        task_layout.addWidget(self.task_stats_label)

        action_layout = QHBoxLayout()
        clear_btn = QPushButton("清除已完成")
        clear_btn.setStyleSheet("QPushButton{background:#fef2f2;color:#991b1b;border:1px solid #fecaca;border-radius:3px;padding:3px 6px;font-size:10px;}QPushButton:hover{background:#fee2e2;}")
        clear_btn.clicked.connect(self.clear_completed_tasks)
        action_layout.addWidget(clear_btn)
        auto_btn = QPushButton("AI生成")
        auto_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border:none;border-radius:3px;padding:3px 6px;font-size:10px;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        auto_btn.clicked.connect(self.ai_generate_tasks)
        action_layout.addWidget(auto_btn)
        task_layout.addLayout(action_layout)
        tabs.addTab(task_tab, "任务")

        version_tab = QWidget()
        version_layout = QVBoxLayout(version_tab)
        version_layout.setContentsMargins(4, 4, 4, 4)
        version_layout.setSpacing(4)
        version_layout.addWidget(QLabel("版本快照"))
        self.version_list = QListWidget()
        self.version_list.setStyleSheet("""
            QListWidget{background:#fafbfc;border:1px solid #e2e8f0;border-radius:6px;padding:2px;font-size:11px;}
            QListWidget::item{padding:6px 4px;border-bottom:1px solid #f1f5f9;border-radius:3px;}
            QListWidget::item:selected{background:#dbeafe;}""")
        self.version_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.version_list.customContextMenuRequested.connect(self.show_version_context_menu)
        version_layout.addWidget(self.version_list, stretch=1)
        snap_btn = QPushButton("保存当前快照")
        snap_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border:none;border-radius:4px;padding:5px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        snap_btn.clicked.connect(self.save_version_snapshot)
        version_layout.addWidget(snap_btn)
        tabs.addTab(version_tab, "版本")

        stats_tab = QWidget()
        stats_layout = QVBoxLayout(stats_tab)
        stats_layout.setContentsMargins(8, 8, 8, 8)
        stats_layout.setSpacing(6)
        self.stats_display = QTextBrowser()
        self.stats_display.setStyleSheet("QTextBrowser{background:#fafbfc;border:1px solid #e2e8f0;border-radius:6px;padding:8px;font-size:11px;color:#334155;}")
        self.stats_display.setHtml("<p style='color:#94a3b8;text-align:center;padding:40px;'>上传文档后显示统计信息</p>")
        stats_layout.addWidget(self.stats_display)
        refresh_btn = QPushButton("刷新统计")
        refresh_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border:none;border-radius:4px;padding:5px 10px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        refresh_btn.clicked.connect(self.refresh_doc_stats)
        stats_layout.addWidget(refresh_btn)
        tabs.addTab(stats_tab, "统计")

        layout.addWidget(tabs)
        return panel

    def create_center_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        doc_header = QHBoxLayout()
        doc_title = QLabel("文档编辑区")
        doc_title.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Bold))
        doc_title.setStyleSheet("color:#1e3a5f;")
        doc_header.addWidget(doc_title)
        doc_header.addStretch()
        self.para_count_label = QLabel("")
        self.para_count_label.setStyleSheet("color:#64748b;font-size:10px;")
        doc_header.addWidget(self.para_count_label)
        layout.addLayout(doc_header)

        upload_area = QFrame()
        upload_area.setStyleSheet("QFrame{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #eff6ff,stop:1 #dbeafe);border:2px dashed #3b82f6;border-radius:8px;padding:6px;}")
        upload_layout = QHBoxLayout(upload_area)
        upload_layout.setContentsMargins(10, 4, 10, 4)
        upload_btn = QPushButton("上传DOCX文档")
        upload_btn.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Bold))
        upload_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border:none;border-radius:6px;padding:6px 16px;font-size:12px;}QPushButton:hover{background:#2563eb;}")
        upload_btn.clicked.connect(self.upload_docx)
        upload_layout.addWidget(upload_btn)
        hint = QLabel("或将.docx文件拖放到此处")
        hint.setStyleSheet("color:#64748b;font-size:10px;font-style:italic;")
        upload_layout.addWidget(hint)
        upload_layout.addStretch()
        layout.addWidget(upload_area)

        self.doc_display = QTextEdit()
        self.doc_display.setReadOnly(False)
        self.doc_display.setFont(QFont("Microsoft YaHei", 11))
        self.doc_display.setStyleSheet("QTextEdit{background:#ffffff;border:2px solid #cbd5e1;border-radius:6px;padding:10px 14px;color:#1e293b;font-size:12pt;}QTextEdit:focus{border-color:#3b82f6;}")
        self.doc_display.setAcceptRichText(True)
        self.doc_display.setPlaceholderText("文档内容将在此显示...\n\n可选上传DOCX文档，右侧对话区也可直接专注于写作与问答。")
        layout.addWidget(self.doc_display, stretch=1)

        edit_bar = QHBoxLayout()
        self.apply_pending_btn = QPushButton("应用修改")
        self.apply_pending_btn.setStyleSheet("QPushButton{background:#059669;color:white;border:none;border-radius:5px;padding:5px 12px;font-size:11px;font-weight:bold;}QPushButton:hover{background:#047857;}")
        self.apply_pending_btn.clicked.connect(self.apply_pending_actions)
        edit_bar.addWidget(self.apply_pending_btn)
        self.pending_count_label = QLabel("待处理: 0")
        self.pending_count_label.setStyleSheet("color:#d97706;font-size:10px;font-weight:bold;")
        edit_bar.addWidget(self.pending_count_label)
        edit_bar.addStretch()
        reject_btn = QPushButton("拒绝")
        reject_btn.setStyleSheet("QPushButton{background:#dc2626;color:white;border:none;border-radius:5px;padding:5px 12px;font-size:11px;}QPushButton:hover{background:#b91c1c;}")
        reject_btn.clicked.connect(self.reject_all_actions)
        edit_bar.addWidget(reject_btn)
        layout.addLayout(edit_bar)
        return panel

    def create_right_panel(self):
        panel = QWidget()
        panel.setMaximumWidth(420)
        panel.setMinimumWidth(260)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        header_layout = QHBoxLayout()
        agent_title = QLabel("文策对话")
        agent_title.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        agent_title.setStyleSheet("color:#0f172a;")
        header_layout.addWidget(agent_title)
        header_layout.addStretch()

        self.mode_combo = QComboBox()
        self.mode_combo.setEditable(False)
        self.mode_combo.addItems(["文档写作", "问题咨询", "创意写作", "学习辅助"])
        self.mode_combo.setCurrentText(self.chat_mode)
        self.mode_combo.setStyleSheet("QComboBox{background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:6px 10px;font-size:11px;color:#0f172a;}")
        self.mode_combo.currentTextChanged.connect(self.on_mode_changed)
        header_layout.addWidget(QLabel("模式:"))
        header_layout.addWidget(self.mode_combo)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        model_items = []
        for m in [self.model] + AVAILABLE_MODELS:
            if m and m not in model_items:
                model_items.append(m)
        self.model_combo.addItems(model_items)
        self.model_combo.setCurrentText(self.model)
        self.model_combo.setStyleSheet("QComboBox{background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:6px 10px;font-size:11px;color:#0f172a;}")
        self.model_combo.currentTextChanged.connect(self.on_model_changed)
        header_layout.addWidget(QLabel("模型:"))
        header_layout.addWidget(self.model_combo)

        self.engine_combo = QComboBox()
        self.engine_combo.setEditable(False)
        self.engine_combo.addItems(["OpenAI API", "本地模型"])
        self.engine_combo.setCurrentText("本地模型" if self.use_local_model else "OpenAI API")
        self.engine_combo.setStyleSheet("QComboBox{background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:6px 10px;font-size:11px;color:#0f172a;}")
        self.engine_combo.currentTextChanged.connect(self.on_engine_changed)
        header_layout.addWidget(QLabel("调用:"))
        header_layout.addWidget(self.engine_combo)

        export_btn = QPushButton("导出")
        export_btn.setFixedSize(50, 26)
        export_btn.setToolTip("导出对话记录")
        export_btn.setStyleSheet("QPushButton{background:#e0f2fe;color:#0369a1;border:1px solid #bae6fd;border-radius:4px;font-size:10px;font-weight:bold;}QPushButton:hover{background:#bae6fd;}")
        export_menu = QMenu(self)
        export_menu.setStyleSheet("QMenu{background:white;border:1px solid #e2e8f0;border-radius:6px;padding:4px;}QMenu::item{padding:6px 16px;border-radius:3px;}QMenu::item:selected{background:#dbeafe;color:#1e3a5f;}")
        txt_act = QAction("导出为 TXT", self)
        txt_act.triggered.connect(self.export_chat_txt)
        html_act = QAction("导出为 HTML", self)
        html_act.triggered.connect(self.export_chat_html)
        export_menu.addAction(txt_act)
        export_menu.addAction(html_act)
        export_btn.setMenu(export_menu)
        header_layout.addWidget(export_btn)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(40, 26)
        clear_btn.setToolTip("清空当前对话")
        clear_btn.setStyleSheet("QPushButton{background:#fef2f2;color:#991b1b;border:1px solid #fecaca;border-radius:4px;font-size:10px;}QPushButton:hover{background:#fee2e2;}")
        clear_btn.clicked.connect(self.clear_chat)
        header_layout.addWidget(clear_btn)
        layout.addLayout(header_layout)

        self.chat_display = QTextBrowser()
        self.chat_display.setStyleSheet("""
            QTextBrowser{background:#f8fafc;border:1px solid #e2e8f0;border-radius:14px;padding:16px;font-size:12px;color:#0f172a;}
            QTextBrowser QWidget { background: transparent; }
        """)
        self.chat_display.setOpenExternalLinks(False)
        self.chat_display.setHtml('<p style="color:#000000;text-align:center;padding:60px 20px;font-size:13px;">'
                                  '<b style="color:#000000;font-size:15px;">文策</b><br/>'
                                  '智能写作与文档助手<br/><br/>'
                                  '无需先上传文档，直接输入指令即可开始。</p>')
        layout.addWidget(self.chat_display, stretch=1)

        quick_layout = QHBoxLayout()
        quick_label = QLabel("快捷:")
        quick_label.setStyleSheet("color:#64748b;font-size:10px;")
        quick_layout.addWidget(quick_label)
        for text, cmd in [("润色全文", "请对全文进行润色优化"), ("修正语法", "请检查并修正全文语法错误"),
                          ("优化结构", "请分析并优化文档结构"), ("生成摘要", "请为文档生成摘要")]:
            btn = QPushButton(text)
            btn.setStyleSheet("QPushButton{background:#e0f2fe;color:#0369a1;border:1px solid #bae6fd;border-radius:4px;padding:3px 6px;font-size:9px;}QPushButton:hover{background:#bae6fd;}")
            btn.clicked.connect(lambda checked, c=cmd: self.send_quick_command(c))
            quick_layout.addWidget(btn)
        layout.addLayout(quick_layout)

        input_layout = QHBoxLayout()
        self.chat_input = QTextEdit()
        self.chat_input.setPlaceholderText("输入编辑指令或问题...")
        self.chat_input.setMaximumHeight(90)
        self.chat_input.setStyleSheet("QTextEdit{background:#ffffff;border:2px solid #cbd5e1;border-radius:12px;padding:10px;font-size:13px;color:#0f172a;}QTextEdit:focus{border-color:#2563eb;}")
        self.chat_input.installEventFilter(self)
        input_layout.addWidget(self.chat_input, stretch=1)

        self.send_btn = QPushButton("发送")
        self.send_btn.setFixedSize(60, 50)
        self.send_btn.setStyleSheet("QPushButton{background:#1e3a5f;color:white;border:none;border-radius:6px;font-size:12px;font-weight:bold;}QPushButton:hover{background:#2563eb;}")
        self.send_btn.clicked.connect(self.send_message)
        input_layout.addWidget(self.send_btn)
        layout.addLayout(input_layout)

        return panel

    def eventFilter(self, obj, event):
        if obj is self.chat_input and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Return and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.send_message()
                return True
        return False

    def on_model_changed(self, model_name):
        if model_name:
            self.model = model_name
            if hasattr(self, 'model_label'):
                self.model_label.setText(f"  {self.model}  ")
            self.update_status(f"已切换模型: {self.model}")

    def on_engine_changed(self, engine_name):
        self.use_local_model = engine_name == "本地模型"
        self.update_status("已切换为本地模型调用" if self.use_local_model else "已切换为OpenAI API调用")

    def on_mode_changed(self, mode_name):
        self.chat_mode = mode_name
        self.update_status(f"已切换模式: {self.chat_mode}")

    def apply_global_style(self):
        self.setStyleSheet(GLOBAL_STYLE)

    def setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+O"), self, self.upload_docx)
        QShortcut(QKeySequence("Ctrl+S"), self, self.save_document)
        QShortcut(QKeySequence("Ctrl+Z"), self, self.undo_last_edit)
        QShortcut(QKeySequence("Ctrl+F"), self, self.open_find_bar)
        QShortcut(QKeySequence("Ctrl+N"), self, self.new_chat_session)
        QShortcut(QKeySequence("Escape"), self, lambda: self.find_bar.setVisible(False))

    def update_status(self, msg):
        if hasattr(self, 'status_bar'):
            self.status_bar.showMessage(msg)

    def set_request_busy(self, busy):
        if hasattr(self, 'send_btn'):
            self.send_btn.setEnabled(not busy)
        if hasattr(self, 'apply_pending_btn'):
            self.apply_pending_btn.setEnabled(not busy)
        if busy:
            self.update_status("请求进行中，请稍候...")

    def upload_docx(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "上传DOCX文档", "", "DOCX文件 (*.docx);;所有文件 (*)")
        if file_path:
            try:
                self.docx_doc.load(file_path)
                self.display_document()
                self.doc_name_label.setText(f"  {self.docx_doc.file_name}")
                self.update_status(f"已加载: {self.docx_doc.file_name}")
                self.chat_history.new_session(self.docx_doc.file_name)
                self.clear_chat_display()
                self.add_system_message(f"文档已加载: {self.docx_doc.file_name}")
                self.refresh_doc_stats()
                self.version_list.clear()
            except Exception as e:
                QMessageBox.critical(self, "错误", f"加载文档失败: {str(e)}")

    def import_knowledge_base(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "导入知识库文件", "",
            "DOCX 文件 (*.docx);;文本文件 (*.txt);;所有文件 (*.*)")
        if not file_paths:
            return
        imported = 0
        for file_path in file_paths:
            if not os.path.exists(file_path):
                continue
            file_name = os.path.basename(file_path)
            content = ""
            file_type = "unknown"
            try:
                if file_path.lower().endswith('.docx'):
                    doc = Document(file_path)
                    content = '\n'.join([p.text for p in doc.paragraphs if p.text.strip()])
                    file_type = 'docx'
                else:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    file_type = 'txt'
            except UnicodeDecodeError:
                try:
                    with open(file_path, 'r', encoding='gbk', errors='ignore') as f:
                        content = f.read()
                    file_type = 'txt'
                except Exception:
                    content = ''
            except Exception:
                content = ''
            if content.strip():
                self.knowledge_base.append({
                    'file_path': file_path,
                    'file_name': file_name,
                    'file_type': file_type,
                    'content': content
                })
                imported += 1
        if imported > 0:
            self.knowledge_label.setText(f"  知识库: {len(self.knowledge_base)}")
            self.add_system_message(f"已导入 {imported} 个知识库文件。")
            self.update_status(f"知识库导入完成：{imported} 个文件")
        else:
            QMessageBox.information(self, "提示", "未能导入任何文件，请检查文件格式。")

    def get_knowledge_base_text(self):
        if not self.knowledge_base:
            return ""
        combined = '\n\n'.join([item['content'] for item in self.knowledge_base])
        return combined[:6000]

    def get_relevant_memory_text(self, query):
        if not self.memory_enabled or self.incognito_mode:
            return ""
        memory_text = retrieve_relevant_memory(query, max_entries=3)
        if memory_text:
            self.update_status("已检索到相关对话记忆，作为参考信息加入API请求")
        return memory_text

    def refresh_memory_label(self):
        try:
            count = len([name for name in os.listdir(MEMORY_DIR) if name.endswith('.json')])
        except Exception:
            count = 0
        if hasattr(self, 'memory_label'):
            self.memory_label.setText(f"记忆: {count}")

    def display_document(self):
        if not self.docx_doc.paragraphs:
            return
        self.doc_display.clear()
        cursor = self.doc_display.textCursor()
        for i, para in enumerate(self.docx_doc.paragraphs):
            if para["text"].strip():
                cursor.insertHtml(f'<p style="margin:2px 0;color:#94a3b8;font-size:9px;">[P{i}]</p>')
                cursor.insertText(para["text"] + "\n")
        self.para_count_label.setText(f"段落: {len(self.docx_doc.paragraphs)} | 字符: {self.docx_doc.get_char_count()}")

    def save_document(self):
        self.sync_display_to_doc()
        if not self.docx_doc.file_path:
            reply = QMessageBox.question(self, "保存文档", "当前文档没有原始文件路径，是否另存为新文件？",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.save_document_as()
            return
        if self.docx_doc.save():
            self.update_status(f"文档已保存: {self.docx_doc.file_name}")
            logger.info("文档保存成功: %s", self.docx_doc.file_path)
        else:
            QMessageBox.critical(self, "错误", "文档保存失败，请检查文件权限或路径。")

    def save_document_as(self):
        if not self.docx_doc.paragraphs:
            QMessageBox.information(self, "提示", "请先上传文档")
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "另存为", "", "DOCX文件 (*.docx)")
        if file_path:
            self.sync_display_to_doc()
            if self.docx_doc.save_as(file_path):
                self.docx_doc.file_path = file_path
                self.docx_doc.file_name = os.path.basename(file_path)
                self.doc_name_label.setText(f"  {self.docx_doc.file_name}")
                self.update_status(f"文档已另存为: {self.docx_doc.file_name}")
                logger.info("文档另存为成功: %s", file_path)
            else:
                logger.error("文档另存失败: %s", file_path)
                QMessageBox.critical(self, "错误", "文档另存为失败，请检查目标路径。")

    def sync_display_to_doc(self):
        text = self.doc_display.toPlainText()
        paragraphs = []
        current_lines = []
        for line in text.splitlines():
            if re.match(r'^\[P\d+\]', line):
                if current_lines:
                    paragraphs.append("\n".join(current_lines).rstrip())
                    current_lines = []
            else:
                current_lines.append(line)
        if current_lines:
            paragraphs.append("\n".join(current_lines).rstrip())

        if paragraphs and len(paragraphs) == len(self.docx_doc.paragraphs):
            for idx, para_text in enumerate(paragraphs):
                self.docx_doc.paragraphs[idx]["text"] = para_text
                if self.docx_doc.paragraphs[idx].get("runs"):
                    first_props = self.docx_doc.paragraphs[idx]["runs"][0][1]
                    self.docx_doc.paragraphs[idx]["runs"] = [(para_text, first_props)]
        elif paragraphs:
            new_paragraphs = []
            for para_text in paragraphs:
                new_paragraphs.append({
                    "text": para_text,
                    "style": "Normal",
                    "runs": [(para_text, {"bold": False, "italic": False, "underline": False,
                                            "font_name": None, "font_size": None, "font_color": None})]
                })
            self.docx_doc.paragraphs = new_paragraphs

    def undo_last_edit(self):
        if self.docx_doc.restore_snapshot():
            if self.docx_doc.edit_history:
                self.docx_doc.edit_history.pop()
            self.display_document()
            self.update_status("已撤销上一次编辑")
        else:
            self.update_status("没有可撤销的操作")

    def reset_document(self):
        if not self.docx_doc.original_paragraphs:
            QMessageBox.information(self, "提示", "没有可重置的文档")
            return
        reply = QMessageBox.question(self, "确认重置", "确定要重置文档到初始状态吗？所有修改将丢失。",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.docx_doc.paragraphs = copy.deepcopy(self.docx_doc.original_paragraphs)
            self.docx_doc.edit_history.clear()
            self.display_document()
            self.update_status("文档已重置到初始状态")

    def save_version_snapshot(self):
        if not self.docx_doc.paragraphs:
            QMessageBox.information(self, "提示", "请先上传文档")
            return
        label, ok = QInputDialog.getText(self, "版本快照", "输入版本标签（可选）:")
        version = self.docx_doc.save_version(label if ok else "")
        item = QListWidgetItem(f"[{version['label']}] {version['timestamp'][:16]} | 编辑{version['edit_count']}次")
        self.version_list.addItem(item)
        self.update_status(f"版本快照已保存: {version['label']}")

    def show_version_context_menu(self, pos):
        item = self.version_list.itemAt(pos)
        if not item:
            return
        menu = QMenu(self)
        restore_act = menu.addAction("恢复此版本")
        delete_act = menu.addAction("删除此版本")
        action = menu.exec(self.version_list.mapToGlobal(pos))
        if action == restore_act:
            idx = self.version_list.row(item)
            if self.docx_doc.restore_version(idx):
                self.display_document()
                self.update_status(f"已恢复到版本 {idx + 1}")
        elif action == delete_act:
            idx = self.version_list.row(item)
            if 0 <= idx < len(self.docx_doc.versions):
                self.docx_doc.versions.pop(idx)
                self.version_list.takeItem(idx)
                self.update_status("版本已删除")

    def show_doc_stats(self):
        self.refresh_doc_stats()
        self.update_status("统计信息已更新")

    def refresh_doc_stats(self):
        if not self.docx_doc.paragraphs:
            self.stats_display.setHtml("<p style='color:#94a3b8;text-align:center;padding:40px;'>上传文档后显示统计信息</p>")
            return
        total_chars = self.docx_doc.get_char_count()
        total_words = self.docx_doc.get_word_count()
        para_count = self.docx_doc.get_paragraph_count()
        sentence_count = self.docx_doc.get_sentence_count()
        edit_count = len(self.docx_doc.edit_history)
        version_count = len(self.docx_doc.versions)
        avg_para_len = total_chars / max(para_count, 1)
        html_content = f"""
        <div style="padding:8px;">
        <h3 style="color:#1e3a5f;margin-bottom:12px;">文档统计</h3>
        <table style="width:100%;border-collapse:collapse;font-size:12px;">
        <tr style="background:#eff6ff;"><td style="padding:6px;border:1px solid #e2e8f0;color:#475569;">总字符数</td><td style="padding:6px;border:1px solid #e2e8f0;font-weight:bold;color:#1e3a5f;">{total_chars}</td></tr>
        <tr><td style="padding:6px;border:1px solid #e2e8f0;color:#475569;">近似词数</td><td style="padding:6px;border:1px solid #e2e8f0;font-weight:bold;color:#1e3a5f;">{total_words}</td></tr>
        <tr style="background:#eff6ff;"><td style="padding:6px;border:1px solid #e2e8f0;color:#475569;">段落数</td><td style="padding:6px;border:1px solid #e2e8f0;font-weight:bold;color:#1e3a5f;">{para_count}</td></tr>
        <tr><td style="padding:6px;border:1px solid #e2e8f0;color:#475569;">句子数(估算)</td><td style="padding:6px;border:1px solid #e2e8f0;font-weight:bold;color:#1e3a5f;">{sentence_count}</td></tr>
        <tr style="background:#eff6ff;"><td style="padding:6px;border:1px solid #e2e8f0;color:#475569;">平均段落长度</td><td style="padding:6px;border:1px solid #e2e8f0;font-weight:bold;color:#1e3a5f;">{avg_para_len:.1f} 字</td></tr>
        <tr><td style="padding:6px;border:1px solid #e2e8f0;color:#475569;">编辑次数</td><td style="padding:6px;border:1px solid #e2e8f0;font-weight:bold;color:#059669;">{edit_count}</td></tr>
        <tr style="background:#eff6ff;"><td style="padding:6px;border:1px solid #e2e8f0;color:#475569;">版本快照数</td><td style="padding:6px;border:1px solid #e2e8f0;font-weight:bold;color:#7c3aed;">{version_count}</td></tr>
        </table>
        </div>"""
        self.stats_display.setHtml(html_content)

    def open_find_bar(self):
        self.find_bar.setVisible(True)
        self.find_input.setFocus()

    def find_in_doc(self):
        keyword = self.find_input.text().strip()
        if not keyword:
            return
        doc_text = self.doc_display.toPlainText()
        positions = [m.start() for m in re.finditer(re.escape(keyword), doc_text)]
        if positions:
            cursor = self.doc_display.textCursor()
            cursor.setPosition(positions[0])
            cursor.setPosition(positions[0] + len(keyword), QTextCursor.MoveMode.KeepAnchor)
            self.doc_display.setTextCursor(cursor)
            self.doc_display.setFocus()
            self.update_status(f"找到 {len(positions)} 处匹配")
        else:
            self.update_status("未找到匹配内容")

    def replace_in_doc(self):
        keyword = self.find_input.text().strip()
        replacement = self.replace_input.text()
        if not keyword:
            return
        cursor = self.doc_display.textCursor()
        selected = cursor.selectedText()
        if selected == keyword:
            cursor.insertText(replacement)
            self.update_status("已替换1处")
            self.find_in_doc()
        else:
            self.find_in_doc()

    def replace_all_in_doc(self):
        keyword = self.find_input.text().strip()
        replacement = self.replace_input.text()
        if not keyword:
            return
        text = self.doc_display.toPlainText()
        count = text.count(keyword)
        if count > 0:
            new_text = text.replace(keyword, replacement)
            self.doc_display.setPlainText(new_text)
            self.update_status(f"已替换 {count} 处")
        else:
            self.update_status("未找到匹配内容")

    def add_task(self):
        name = self.task_input.text().strip()
        if not name:
            return
        task = TaskItem(name)
        self.tasks.append(task)
        self.task_input.clear()
        self.refresh_task_list()
        self.update_status(f"任务已添加: {name}")

    def refresh_task_list(self):
        filter_text = self.filter_combo.currentText()
        self.task_list.clear()
        status_map = {"待处理": "pending", "进行中": "in_progress", "已完成": "completed"}
        for task in self.tasks:
            if filter_text != "全部" and task.status != status_map.get(filter_text, ""):
                continue
            status_icon = {"pending": "[ ]", "in_progress": "[>]", "completed": "[x]"}.get(task.status, "[ ]")
            item = QListWidgetItem(f"{status_icon} {task.name}")
            if task.status == "completed":
                item.setForeground(QColor("#94a3b8"))
                f = item.font()
                f.setStrikeOut(True)
                item.setFont(f)
            item.setData(Qt.ItemDataRole.UserRole, task.id)
            self.task_list.addItem(item)
        pending = sum(1 for t in self.tasks if t.status == "pending")
        progress = sum(1 for t in self.tasks if t.status == "in_progress")
        done = sum(1 for t in self.tasks if t.status == "completed")
        self.task_stats_label.setText(f"任务: {len(self.tasks)} | 待{pending} | 进行{progress} | 完{done}")

    def show_task_context_menu(self, pos):
        item = self.task_list.itemAt(pos)
        if not item:
            return
        task_id = item.data(Qt.ItemDataRole.UserRole)
        task = next((t for t in self.tasks if t.id == task_id), None)
        if not task:
            return
        menu = QMenu(self)
        menu.setStyleSheet("QMenu{background:white;border:1px solid #e2e8f0;border-radius:6px;padding:4px;}QMenu::item{padding:6px 16px;border-radius:3px;}QMenu::item:selected{background:#dbeafe;color:#1e3a5f;}")
        send_action = menu.addAction("发送任务")
        if task.status == "pending":
            menu.addAction("开始处理")
        if task.status in ("pending", "in_progress"):
            menu.addAction("标记完成")
        if task.status == "completed":
            menu.addAction("重新打开")
        menu.addAction("删除任务")
        action = menu.exec(self.task_list.mapToGlobal(pos))
        if action:
            if action == send_action:
                self.send_task_to_agent(task)
            elif task.status == "pending" and action.text() == "开始处理":
                task.status = "in_progress"
            elif action.text() == "标记完成":
                task.status = "completed"
            elif action.text() == "重新打开":
                task.status = "pending"
            elif action.text() == "删除任务":
                self.tasks.remove(task)
            self.refresh_task_list()

    def edit_task_name(self, item):
        task_id = item.data(Qt.ItemDataRole.UserRole)
        task = next((t for t in self.tasks if t.id == task_id), None)
        if task:
            new_name, ok = QInputDialog.getText(self, "编辑任务", "任务名称:", text=task.name)
            if ok and new_name.strip():
                task.name = new_name.strip()
                self.refresh_task_list()

    def send_task_to_agent(self, task):
        prompt = task.name
        if task.description:
            prompt += f"。任务描述：{task.description}"
        self.chat_input.setPlainText(prompt)
        task.status = "in_progress"
        self.refresh_task_list()
        self.send_message()

    def clear_completed_tasks(self):
        self.tasks = [t for t in self.tasks if t.status != "completed"]
        self.refresh_task_list()

    def ai_generate_tasks(self):
        if not self.docx_doc.paragraphs:
            QMessageBox.information(self, "提示", "请先上传文档")
            return
        doc_text = self.docx_doc.get_full_text()[:3000]
        messages = [
            {"role": "system", "content": "你是文档编辑助手。根据文档内容，生成3-5个编辑任务建议。每个任务一行，格式为：任务名|任务描述。不要输出其他内容。"},
            {"role": "user", "content": f"请分析以下文档，生成编辑任务建议：\n\n{doc_text}"}
        ]
        self.update_status("AI正在生成任务建议...")
        self.set_request_busy(True)
        self.worker = ApiWorker(self.api_key, self.model, messages, stream=False, temperature=0.7)
        self.worker.finished.connect(self._on_tasks_generated)
        self.worker.error.connect(self._on_tasks_generation_error)
        self.worker.start()

    def _on_tasks_generated(self, result):
        self.set_request_busy(False)
        lines = [l.strip() for l in result.strip().split("\n") if l.strip()]
        for line in lines:
            parts = line.split("|", 1)
            name = parts[0].strip().lstrip("0123456789.-) ")
            desc = parts[1].strip() if len(parts) > 1 else ""
            if name:
                task = TaskItem(name, desc)
                self.tasks.append(task)
        self.refresh_task_list()
        self.update_status(f"AI已生成 {len(lines)} 个任务建议")

    def _on_tasks_generation_error(self, error_msg):
        self.set_request_busy(False)
        self.update_status(f"任务生成失败: {error_msg}")
        self.add_system_message(f"任务生成失败: {error_msg}")

    def build_local_prompt(self, user_text):
        prompt_parts = ["系统: " + SYSTEM_PROMPT.strip()]
        prompt_parts.append(f"当前对话模式：{self.chat_mode}。请按照该模式回答。")
        if self.docx_doc.paragraphs:
            prompt_parts.append("当前文档内容如下（段落编号从0开始）：\n" + self.docx_doc.get_full_text()[:4000])
        else:
            prompt_parts.append("当前未上传文档。你可以直接回答用户问题或执行写作/编辑任务。")
        kb_text = self.get_knowledge_base_text()
        if kb_text:
            prompt_parts.append("以下是已导入的知识库内容，可用于回答用户问题：\n" + kb_text[:3000])
        if self.incognito_mode:
            history_messages = self.incognito_history
        else:
            history_messages = self.chat_history.sessions.get(self.chat_history.current_session, {}).get("messages", [])
        if history_messages:
            prompt_parts.append("历史对话参考：")
            for message in history_messages[-6:]:
                role = "用户" if message.get("role") == "user" else "助手"
                prompt_parts.append(f"{role}: {message.get('content', '')}")
        prompt_parts.append(f"用户: {user_text}")
        prompt_parts.append("助手:")
        return "\n".join(prompt_parts)

    def send_message(self):
        worker = getattr(self, 'worker', None)
        if worker is not None and worker.isRunning():
            self.update_status("当前请求尚未完成，请稍后再试。")
            return
        text = self.chat_input.toPlainText().strip()
        if not text:
            return
        self.set_request_busy(True)
        if self.use_local_model:
            self.chat_input.clear()
            self.add_user_message(text)
            prompt = self.build_local_prompt(text)
            self.update_status("本地模型正在思考...")
            try:
                full_text = generate_with_local_model(
                    self.local_model_dir,
                    prompt,
                    max_new_tokens=256,
                    temperature=self.temperature,
                    top_p=0.9,
                )
            except Exception as e:
                self._on_response_error(f"本地模型生成失败: {e}")
                return
            self._on_response_finished(full_text)
            return
        if not self.api_key:
            self.set_request_busy(False)
            QMessageBox.warning(
                self,
                "缺少API Key",
                "当前未配置API Key，无法发送请求。请前往设置页面填写或配置环境变量 GEMAI_API_KEY、OPENAI_API_KEY 或 DASHSCOPE_API_KEY。",
            )
            logger.warning("尝试发送消息但未配置API Key")
            return
        self.chat_input.clear()
        self.add_user_message(text)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.append({"role": "system", "content": f"当前对话模式：{self.chat_mode}。请按照该模式回答。"})
        if self.docx_doc.paragraphs:
            doc_context = self.docx_doc.get_full_text()[:6000]
            messages.append({"role": "system", "content": f"当前文档内容如下（段落编号从0开始）：\n{doc_context}"})
        else:
            messages.append({"role": "system", "content": "当前未上传文档。你可以直接回答用户问题或执行写作/编辑任务。"})
        kb_text = self.get_knowledge_base_text()
        if kb_text:
            messages.append({"role": "system", "content": f"以下是已导入的知识库内容，可用于回答用户问题：\n{kb_text}"})
        if self.incognito_mode:
            self.incognito_history.append({"role": "user", "content": text, "display_text": text})
            api_msgs = [{"role": m["role"], "content": m["content"]} for m in self.incognito_history]
        else:
            self.chat_history.add_message("user", text, text)
            api_msgs = self.chat_history.get_api_messages()
        memory_text = self.get_relevant_memory_text(text)
        if memory_text:
            messages.append({"role": "system", "content": f"以下是从历史对话中检索到的相关经验，请参考它们回答用户问题：\n{memory_text}"})
        recent_msgs = api_msgs[-10:] if len(api_msgs) > 10 else api_msgs
        messages.extend(recent_msgs)
        self.update_status("文策正在思考...")
        self.worker = ApiWorker(self.api_key, self.model, messages, stream=True, temperature=self.temperature)
        self._streaming_position = None
        self._streaming_text = ""
        self._streaming_raw = ""
        self.worker.stream_chunk.connect(self._on_stream_chunk)
        self.worker.finished.connect(self._on_response_finished)
        self.worker.error.connect(self._on_response_error)
        self.worker.start()

    def send_quick_command(self, cmd):
        self.chat_input.setPlainText(cmd)
        self.send_message()

    def _on_stream_chunk(self, chunk):
        self._streaming_raw += chunk
        display_text = format_display_text(self._streaming_raw)
        if display_text != self._streaming_text:
            self._streaming_text = display_text
            self._update_agent_display(display_text)

    def _update_agent_display(self, text):
        cursor = self.chat_display.textCursor()
        if self._streaming_position is not None:
            cursor.setPosition(self._streaming_position)
            cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
        else:
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self._streaming_position = cursor.position()
            cursor.insertHtml('<div style="margin:10px 0;padding:14px 16px;background:#ffffff;border-radius:18px;border:1px solid #e2e8f0;box-shadow:0 1px 4px rgba(15,23,42,0.08);">'
                              '<div style="font-size:11px;color:#0f172a;font-weight:bold;margin-bottom:6px;">文策</div>')
        escaped = html.escape(text).replace("\n", "<br>")
        cursor.insertHtml(f'<div style="color:#0f172a;font-size:13px;line-height:1.7;">{escaped}</div></div>')
        cursor.insertHtml('<div style="height:1px;background:#e2e8f0;margin:10px 0;"></div>')
        self.chat_display.setTextCursor(cursor)
        self.chat_display.ensureCursorVisible()

    def _on_response_finished(self, full_text):
        display_text = format_display_text(full_text)
        if self.incognito_mode:
            self.incognito_history.append({"role": "assistant", "content": full_text, "display_text": display_text})
        else:
            self.chat_history.add_message("assistant", full_text, display_text)
            self.chat_history.save_to_file()
            self.refresh_memory_label()
        actions = parse_edit_actions(full_text)
        if actions:
            self.pending_actions.extend(actions)
            self.pending_count_label.setText(f"待处理: {len(self.pending_actions)}")
            self.add_system_message(f"检测到 {len(actions)} 条编辑指令，点击「应用修改」执行")
        self._streaming_position = None
        self._streaming_text = ""
        self._streaming_raw = ""
        self.set_request_busy(False)
        self.update_status("文策回复完成")

    def _on_response_error(self, error_msg):
        self.add_system_message(f"请求出错: {error_msg}")
        self._streaming_position = None
        self._streaming_text = ""
        self._streaming_raw = ""
        self.set_request_busy(False)
        self.update_status(f"请求出错: {error_msg}")

    def add_user_message(self, text):
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        escaped = html.escape(text).replace("\n", "<br>")
        cursor.insertHtml('<div style="margin:10px 0;padding:14px 16px;background:#e0f2fe;border-radius:18px;margin-left:20%;border:1px solid #bae6fd;">'
                          f'<div style="font-size:11px;color:#0f172a;font-weight:bold;margin-bottom:6px;">你</div>'
                          f'<div style="color:#0f172a;font-size:13px;line-height:1.7;">{escaped}</div></div>')
        cursor.insertHtml('<div style="height:1px;background:#e2e8f0;margin:10px 0;"></div>')
        self.chat_display.setTextCursor(cursor)
        self.chat_display.ensureCursorVisible()

    def add_system_message(self, text):
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        escaped = html.escape(text).replace("\n", "<br>")
        cursor.insertHtml(f'<div style="margin:6px 0;padding:10px 14px;background:#f1f5f9;border-radius:12px;border:1px solid #e2e8f0;text-align:center;">'
                          f'<span style="color:#475569;font-size:11px;">{escaped}</span></div>')
        cursor.insertHtml('<div style="height:1px;background:#e2e8f0;margin:10px 0;"></div>')
        self.chat_display.setTextCursor(cursor)
        self.chat_display.ensureCursorVisible()

    def clear_chat_display(self):
        self.chat_display.setHtml("")

    def clear_chat(self):
        if not self.incognito_mode:
            self.chat_history.save_to_file()
        self.chat_history.new_session(self.docx_doc.file_name if self.docx_doc.file_name else "")
        self.incognito_history.clear()
        self.show_welcome_screen()
        self.refresh_session_list()
        self.update_status("对话已清空")

    def new_chat_session(self):
        if not self.incognito_mode:
            self.chat_history.save_to_file()
        self.chat_history.new_session(self.docx_doc.file_name if self.docx_doc.file_name else "")
        self.incognito_history.clear()
        self.show_welcome_screen()
        self.refresh_session_list()
        self.update_status("新对话已创建")

    def toggle_incognito_mode(self, checked):
        self.incognito_mode = checked
        if not checked:
            self.incognito_history.clear()
        self.update_status("无痕对话已开启" if checked else "无痕对话已关闭")
        self.incognito_action.setIcon(get_standard_icon(QStyle.StandardPixmap.SP_DialogYesButton) if checked else get_standard_icon(QStyle.StandardPixmap.SP_BrowserStop))

    def refresh_session_list(self):
        if not hasattr(self, 'session_list_widget'):
            return
        self.session_list_widget.clear()
        sessions = self.chat_history.list_saved_sessions()
        for s in sessions:
            item = QListWidgetItem(f"[{s['created_at'][:16]}] {s['doc_name']} ({s['message_count']}条)")
            item.setData(Qt.ItemDataRole.UserRole, s['filepath'])
            self.session_list_widget.addItem(item)

    def load_selected_session(self):
        item = self.session_list_widget.currentItem()
        if not item:
            return
        filepath = item.data(Qt.ItemDataRole.UserRole)
        session = self.chat_history.load_session(filepath)
        if session:
            self.clear_chat_display()
            for entry in session.get("display_log", []):
                role = entry["role"]
                text = entry["text"]
                if role == "user":
                    self.add_user_message(text)
                elif role == "assistant":
                    cursor = self.chat_display.textCursor()
                    cursor.movePosition(QTextCursor.MoveOperation.End)
                    escaped = html.escape(text).replace("\n", "<br>")
                    cursor.insertHtml('<div style="margin:8px 0;padding:8px 12px;background:white;border-radius:8px;border-left:3px solid #000000;">'
                                      '<div style="font-size:10px;color:#000000;font-weight:bold;margin-bottom:4px;">文策</div>'
                                      f'<div style="color:#000000;font-size:12px;line-height:1.6;">{escaped}</div></div>')
                    self.chat_display.setTextCursor(cursor)
                elif role == "system":
                    self.add_system_message(text)
            self.update_status("已加载选中会话")
            self.refresh_session_list()

    def delete_selected_session(self):
        items = self.session_list_widget.selectedItems()
        if not items:
            return
        reply = QMessageBox.question(self, "确认删除", f"确定要删除这 {len(items)} 条会话吗？",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        failed = 0
        for item in items:
            filepath = item.data(Qt.ItemDataRole.UserRole)
            if self.chat_history.delete_saved_session(filepath):
                self.session_list_widget.takeItem(self.session_list_widget.row(item))
            else:
                failed += 1
        self.refresh_session_list()
        if failed:
            QMessageBox.critical(self, "错误", f"有 {failed} 条会话删除失败，请重试。")
        else:
            self.update_status("会话已删除")

    def show_welcome_screen(self):
        self.clear_chat_display()
        self.chat_display.setHtml(
            '<div style="padding:80px 20px;text-align:center;color:#000000;">'
            '<div style="font-size:28px;font-weight:bold;margin-bottom:16px;">Hi, 欢迎使用文策</div>'
            '<div style="font-size:14px;line-height:1.8;max-width:520px;margin:0 auto;">'
            '这里是智能写作与文档助手，不需要先上传文档，直接输入指令即可。</div></div>')
        self.chat_display.moveCursor(QTextCursor.MoveOperation.End)

    def apply_pending_actions(self):
        if not self.pending_actions:
            QMessageBox.information(self, "提示", "没有待处理的编辑指令")
            return
        applied = 0
        failed = 0
        for action in self.pending_actions:
            if self.docx_doc.apply_edit(action):
                applied += 1
            else:
                failed += 1
        self.pending_actions.clear()
        self.pending_count_label.setText("待处理: 0")
        self.display_document()
        self.refresh_doc_stats()
        result_msg = f"已应用 {applied} 条修改"
        if failed > 0:
            result_msg += f"，{failed} 条失败"
        self.add_system_message(result_msg)
        self.update_status(result_msg)

    def reject_all_actions(self):
        count = len(self.pending_actions)
        self.pending_actions.clear()
        self.pending_count_label.setText("待处理: 0")
        self.add_system_message(f"已拒绝 {count} 条编辑指令")
        self.update_status(f"已拒绝 {count} 条编辑指令")

    def export_chat_txt(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "导出对话为TXT", os.path.join(EXPORT_DIR, "chat.txt"), "文本文件 (*.txt)")
        if file_path:
            self.chat_history.export_as_text(file_path)
            self.update_status(f"对话已导出: {file_path}")

    def export_chat_html(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "导出对话为HTML", os.path.join(EXPORT_DIR, "chat.html"), "HTML文件 (*.html)")
        if file_path:
            self.chat_history.export_as_html(file_path)
            self.update_status(f"对话已导出: {file_path}")

    def show_history(self):
        dialog = HistoryDialog(self, self.chat_history)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_filepath:
            session = self.chat_history.load_session(dialog.selected_filepath)
            if session:
                self.clear_chat_display()
                for entry in session.get("display_log", []):
                    role = entry["role"]
                    text = entry["text"]
                    if role == "user":
                        self.add_user_message(text)
                    elif role == "assistant":
                        cursor = self.chat_display.textCursor()
                        cursor.movePosition(QTextCursor.MoveOperation.End)
                        escaped = html.escape(text).replace("\n", "<br>")
                        cursor.insertHtml('<div style="margin:8px 0;padding:8px 12px;background:white;border-radius:8px;border-left:3px solid #000000;">'
                                          '<div style="font-size:10px;color:#000000;font-weight:bold;margin-bottom:4px;">文策</div>'
                                          f'<div style="color:#000000;font-size:12px;line-height:1.6;">{escaped}</div></div>')
                        self.chat_display.setTextCursor(cursor)
                    elif role == "system":
                        self.add_system_message(text)
                self.update_status("历史对话已加载")


    def closeEvent(self, event):
        if not self.incognito_mode:
            self.chat_history.save_to_file()
        else:
            logger.info("无痕对话模式下关闭窗口，不保存历史")
        event.accept()

    def open_settings(self):
        dialog = SettingsDialog(self, self.api_key, self.model, self.temperature, self.use_local_model, self.local_model_dir)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            values = dialog.get_values()
            if values["api_key"]:
                self.api_key = values["api_key"]
            if values["model"]:
                self.model = values["model"]
                if hasattr(self, 'model_combo'):
                    self.model_combo.setCurrentText(self.model)
            self.temperature = values["temperature"]
            self.use_local_model = values["use_local_model"]
            self.local_model_dir = values["local_model_dir"] or os.path.join(APP_DIR, "local_model")
            if hasattr(self, 'engine_combo'):
                self.engine_combo.setCurrentText("本地模型" if self.use_local_model else "OpenAI API")
            self.model_label.setText(f"  {self.model}  ")
            save_app_config({
                "api_key": self.api_key,
                "model": self.model,
                "use_local_model": self.use_local_model,
                "local_model_dir": self.local_model_dir,
            })
            self.update_status(f"设置已更新 - 模型: {self.model}, 温度: {self.temperature:.1f}, 调用: {'本地模型' if self.use_local_model else 'OpenAI API'}")


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#f0f4f8"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#1e293b"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#f8fafc"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#1e293b"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#e2e8f0"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#1e293b"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#1e3a5f"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    app.setPalette(palette)
    window = DocEditAgentWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()