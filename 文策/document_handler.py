import copy
import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from docx import Document
from docx.shared import Pt, RGBColor

from utils import VERSIONS_DIR, logger

MAX_SNAPSHOT_HISTORY = 50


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
        return {
            "action_type": self.action_type,
            "paragraph_index": self.paragraph_index,
            "old_text": self.old_text,
            "new_text": self.new_text,
            "text": self.text,
            "applied": self.applied,
            "timestamp": self.timestamp.isoformat(),
        }

    @classmethod
    def from_dict(cls, data):
        action = cls(
            data["action_type"],
            data["paragraph_index"],
            data.get("old_text", ""),
            data.get("new_text", ""),
            data.get("text", ""),
        )
        action.applied = data.get("applied", False)
        action.timestamp = datetime.fromisoformat(data["timestamp"])
        return action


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
        self.file_name = file_path and file_path.split(os.sep)[-1] or ""
        self.doc = Document(file_path)
        self.paragraphs = []
        for p in self.doc.paragraphs:
            self.paragraphs.append(
                {
                    "text": p.text,
                    "style": p.style.name if p.style else "Normal",
                    "runs": [
                        (
                            r.text,
                            {
                                "bold": r.bold,
                                "italic": r.italic,
                                "underline": r.underline,
                                "font_name": r.font.name,
                                "font_size": r.font.size.pt if r.font.size else None,
                                "font_color": str(r.font.color.rgb) if r.font.color and r.font.color.rgb else None,
                            },
                        )
                        for r in p.runs
                    ],
                }
            )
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
        version = {
            "timestamp": datetime.now().isoformat(),
            "label": label or f"v{len(self.versions) + 1}",
            "paragraphs": copy.deepcopy(self.paragraphs),
            "edit_count": len(self.edit_history),
        }
        self.versions.append(version)
        version_path = os.path.join(VERSIONS_DIR, f"version_{len(self.versions)}.json")
        try:
            with open(version_path, "w", encoding="utf-8") as f:
                json.dump(version, f, ensure_ascii=False, indent=2)
        except OSError:
            pass
        return version

    def restore_version(self, version_index):
        if 0 <= version_index < len(self.versions):
            self.paragraphs = copy.deepcopy(self.versions[version_index]["paragraphs"])
            self.save_snapshot()
            return True
        return False

    def save_snapshot(self) -> None:
        self.snapshots.append(copy.deepcopy(self.paragraphs))
        if len(self.snapshots) > MAX_SNAPSHOT_HISTORY:
            self.snapshots.pop(0)

    def _apply_run_properties(self, run: Any, props: Dict[str, Any]) -> None:
        if props.get("bold") is not None:
            run.bold = props["bold"]
        if props.get("italic") is not None:
            run.italic = props["italic"]
        if props.get("underline") is not None:
            run.underline = props["underline"]
        if props.get("font_name"):
            try:
                run.font.name = props["font_name"]
            except Exception:
                pass
        if props.get("font_size") is not None:
            try:
                run.font.size = Pt(float(props["font_size"]))
            except Exception:
                pass
        if props.get("font_color"):
            try:
                run.font.color.rgb = RGBColor.from_string(str(props["font_color"]))
            except Exception:
                pass

    def _rebuild_document_paragraphs(self) -> None:
        if not self.doc:
            return
        for para in list(self.doc.paragraphs):
            try:
                para._p.getparent().remove(para._p)
            except Exception:
                pass
        for para_data in self.paragraphs:
            p = self.doc.add_paragraph()
            style_name = para_data.get("style", "Normal")
            if style_name and style_name in self.doc.styles:
                try:
                    p.style = self.doc.styles[style_name]
                except Exception:
                    pass
            for run_text, props in para_data.get("runs", [(para_data.get("text", ""), {})]):
                new_run = p.add_run(run_text)
                self._apply_run_properties(new_run, props)

    def restore_snapshot(self) -> bool:
        if len(self.snapshots) > 1:
            self.snapshots.pop()
            self.paragraphs = copy.deepcopy(self.snapshots[-1])
            return True
        return False

    def apply_edit(self, action):
        if action.action_type == "replace" and 0 <= action.paragraph_index < len(self.paragraphs):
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
        if action.action_type == "delete" and 0 <= action.paragraph_index < len(self.paragraphs):
            self.save_snapshot()
            action.old_text = self.paragraphs[action.paragraph_index]["text"]
            self.paragraphs.pop(action.paragraph_index)
            action.applied = True
            self.edit_history.append(action)
            return True
        if action.action_type == "insert":
            self.save_snapshot()
            insert_idx = min(action.paragraph_index, len(self.paragraphs))
            self.paragraphs.insert(
                insert_idx,
                {
                    "text": action.text,
                    "style": "Normal",
                    "runs": [
                        (
                            action.text,
                            {
                                "bold": False,
                                "italic": False,
                                "underline": False,
                                "font_name": None,
                                "font_size": None,
                                "font_color": None,
                            },
                        )
                    ],
                },
            )
            action.applied = True
            self.edit_history.append(action)
            return True
        return False

    def save(self, save_path: Optional[str] = None) -> bool:
        path = save_path or self.file_path
        if not self.doc or not path:
            logger.warning("尝试保存文档时缺少DOCX对象或路径")
            return False
        try:
            if len(self.doc.paragraphs) != len(self.paragraphs):
                self._rebuild_document_paragraphs()
            else:
                for i, p in enumerate(self.doc.paragraphs):
                    target_para = self.paragraphs[i]
                    style_name = target_para.get("style", "Normal")
                    if style_name and style_name in self.doc.styles:
                        try:
                            p.style = self.doc.styles[style_name]
                        except Exception:
                            pass
                    for run in list(p.runs):
                        try:
                            p._p.remove(run._r)
                        except Exception:
                            run.text = ""
                    for run_text, props in target_para.get("runs", [(target_para.get("text", ""), {})]):
                        new_run = p.add_run(run_text)
                        self._apply_run_properties(new_run, props)
            self.doc.save(path)
            logger.info("文档已保存到 %s", path)
            return True
        except Exception as e:
            logger.error("DOCX 保存失败: %s", str(e))
            return False

    def save_as(self, save_path: str) -> bool:
        return self.save(save_path)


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
        actions.append(
            EditAction(
                action_type=action_type,
                paragraph_index=int(data.get("paragraph_index", 0)) if str(data.get("paragraph_index", "")).isdigit() else 0,
                old_text=data.get("old_text", ""),
                new_text=data.get("new_text", ""),
                text=data.get("text", ""),
            )
        )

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
