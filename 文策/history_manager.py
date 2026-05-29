import html
import json
import os
import logging
from datetime import datetime

from local_memory import save_memory_record
from utils import HISTORY_DIR, logger


class ChatHistory:
    def __init__(self):
        self.sessions = {}
        self.current_session = None

    def new_session(self, doc_name=""):
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.current_session = session_id
        self.sessions[session_id] = {
            "doc_name": doc_name,
            "created_at": datetime.now().isoformat(),
            "messages": [],
            "display_log": [],
        }
        return session_id

    def add_message(self, role, content, display_text=""):
        if not self.current_session:
            self.new_session()
        session = self.sessions[self.current_session]
        session["messages"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })
        if display_text:
            session["display_log"].append({
                "role": role,
                "text": display_text,
                "timestamp": datetime.now().isoformat(),
            })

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
        except OSError:
            return False

    def export_as_text(self, filepath):
        if not self.current_session:
            return
        session = self.sessions[self.current_session]
        lines = [
            f"对话记录 - {session.get('doc_name', '未知文档')}",
            f"时间: {session.get('created_at', '')}",
            "=" * 50,
            "",
        ]
        for entry in session.get("display_log", []):
            role_label = {"user": "你", "assistant": "文策", "system": "系统"}.get(entry["role"], entry["role"])
            lines.append(f"【{role_label}】({entry.get('timestamp', '')})")
            lines.append(entry["text"])
            lines.append("")
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        except OSError:
            pass

    def export_as_html(self, filepath):
        if not self.current_session:
            return
        session = self.sessions[self.current_session]
        parts = [
            f"""<!DOCTYPE html><html><head><meta charset=\"utf-8\">""",
            f"<title>对话记录 - {html.escape(session.get('doc_name', ''))}</title>",
            "<style>body{font-family:\"Microsoft YaHei\",sans-serif;max-width:800px;margin:0 auto;padding:20px;background:#f8fafc}" \
            ".msg{margin:12px 0;padding:10px 14px;border-radius:10px}" \
            ".user{background:#1e3a5f;color:#e0f2fe;margin-left:20%}" \
            ".agent{background:#e0f2fe;color:#1e293b;margin-right:20%}" \
            ".system{background:#f1f5f9;color:#475569;text-align:center;font-size:12px}" \
            ".role{font-weight:bold;font-size:11px;margin-bottom:4px}" \
            ".time{font-size:9px;color:#94a3b8}</style></head><body>",
            f"<h2>对话记录 - {html.escape(session.get('doc_name', ''))}</h2>",
        ]
        for entry in session.get("display_log", []):
            role = entry["role"]
            css = {"user": "user", "assistant": "agent", "system": "system"}.get(role, "system")
            label = {"user": "你", "assistant": "文策", "system": "系统"}.get(role, role)
            escaped = html.escape(entry["text"]).replace("\n", "<br>")
            parts.append(
                f'<div class="msg {css}"><div class="role">{label}</div>'
                f'<div class="time">{entry.get("timestamp", "")}</div><div>{escaped}</div></div>'
            )
        parts.append("</body></html>")
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("\n".join(parts))
        except OSError:
            pass

    def load_session(self, filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                session = json.load(f)
            session_id = os.path.basename(filepath).replace("chat_", "").replace(".json", "")
            self.sessions[session_id] = session
            self.current_session = session_id
            return session
        except (OSError, json.JSONDecodeError):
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
                        sessions.append(
                            {
                                "id": fname.replace("chat_", "").replace(".json", ""),
                                "doc_name": data.get("doc_name", "未知"),
                                "created_at": data.get("created_at", ""),
                                "message_count": len(data.get("display_log", [])),
                                "filepath": fpath,
                            }
                        )
                    except (OSError, json.JSONDecodeError):
                        continue
        return sessions
