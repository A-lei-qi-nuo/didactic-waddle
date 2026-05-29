import html
import json
import os
import re
import time
import tempfile
from PyQt6.QtWidgets import QMessageBox, QMenu, QListWidgetItem, QFileDialog, QDialog, QStyle
from PyQt6.QtGui import QTextCursor
from PyQt6.QtCore import Qt, QEvent

MAX_PENDING_ACTIONS = 50

from api_worker import ApiWorker, LocalModelWorker
from document_handler import DocxDocument, parse_edit_actions
from local_memory import retrieve_relevant_memory
from ui_dialogs import DiffPreviewDialog, HistoryDialog, SettingsDialog, StructuredDataDialog
from utils import APP_DIR, SYSTEM_PROMPT, logger, EXPORT_DIR, save_app_config


class ChatAreaMixin:
    def eventFilter(self, obj, event):
        chat_input = getattr(self, 'chat_input', None)
        if obj is chat_input and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Return and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.send_message()
                return True
        if obj is getattr(self, 'upload_area', None):
            if event.type() == QEvent.Type.DragEnter:
                mime = event.mimeData()
                if mime.hasUrls() and any(url.toLocalFile().lower().endswith('.docx') for url in mime.urls()):
                    event.acceptProposedAction()
                    return True
            if event.type() == QEvent.Type.Drop:
                mime = event.mimeData()
                urls = mime.urls()
                if urls:
                    file_path = urls[0].toLocalFile()
                    if file_path.lower().endswith('.docx'):
                        self.upload_docx_from_path(file_path)
                        event.acceptProposedAction()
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

    def set_request_busy(self, busy):
        if hasattr(self, 'send_btn'):
            self.send_btn.setEnabled(not busy)
        if hasattr(self, 'cancel_btn'):
            self.cancel_btn.setEnabled(busy)
        if hasattr(self, 'apply_pending_btn'):
            self.apply_pending_btn.setEnabled(not busy)
        if busy:
            self.update_status("请求进行中，请稍候...")

    def get_relevant_memory_text(self, query):
        if not self.memory_enabled or self.incognito_mode:
            return ""
        memory_text = retrieve_relevant_memory(query, max_entries=3)
        if memory_text:
            self.update_status("已检索到相关对话记忆，作为参考信息加入API请求")
        return memory_text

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
        if getattr(self, 'worker', None) and self.worker.isRunning():
            self.update_status("当前请求尚未完成，请稍后再试。")
            return
        text = self.chat_input.toPlainText().strip()
        if not text:
            return
        self._last_user_query = text
        self.set_request_busy(True)
        if self.use_local_model:
            self.chat_input.clear()
            self.add_user_message(text)
            prompt = self.build_local_prompt(text)
            self.update_status("本地模型正在思考...")
            if not self.local_model_dir or not os.path.isdir(self.local_model_dir):
                self._on_response_error("无效的本地模型目录，请在设置中确认路径。")
                return
            self.worker = LocalModelWorker(
                self.local_model_dir,
                prompt,
                temperature=self.temperature,
                top_p=0.9,
                max_new_tokens=256,
            )
            self.worker.finished.connect(self._on_response_finished)
            self.worker.error.connect(self._on_response_error)
            self.worker.start()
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
        display_text = html.escape(self._streaming_raw).replace('\n', '<br>')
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
        cursor.insertHtml(f'<div style="color:#0f172a;font-size:13px;line-height:1.7;">{text}</div></div>')
        cursor.insertHtml('<div style="height:1px;background:#e2e8f0;margin:10px 0;"></div>')
        self.chat_display.setTextCursor(cursor)
        self.chat_display.ensureCursorVisible()

    def _on_response_finished(self, full_text):
        display_text = full_text.strip()
        if self._streaming_position is None:
            self.add_assistant_message(display_text)
        if self.incognito_mode:
            self.incognito_history.append({"role": "assistant", "content": full_text, "display_text": display_text})
        else:
            self.chat_history.add_message("assistant", full_text, display_text)
            self.chat_history.save_to_file()
            self.refresh_memory_label()
        actions = parse_edit_actions(full_text)
        if actions:
            self.pending_actions.extend(actions)
            if len(self.pending_actions) > MAX_PENDING_ACTIONS:
                self.pending_actions = self.pending_actions[-MAX_PENDING_ACTIONS:]
            self.pending_count_label.setText(f"待处理: {len(self.pending_actions)}")
            self.add_system_message(f"检测到 {len(actions)} 条编辑指令，点击「应用修改」执行")
        else:
            structured_data = self.extract_structured_json(full_text)
            if self.should_show_structured_output(structured_data):
                self.show_structured_output(structured_data)
            elif self.docx_doc.paragraphs and self.chat_mode == "文档写作" and len(full_text.strip()) > 100:
                self.prompt_stage_ai_output(full_text)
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

    def add_assistant_message(self, text):
        cursor = self.chat_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        escaped = html.escape(text).replace("\n", "<br>")
        cursor.insertHtml('<div style="margin:10px 0;padding:14px 16px;background:#ffffff;border-radius:18px;border:1px solid #e2e8f0;box-shadow:0 1px 4px rgba(15,23,42,0.08);">'
                          '<div style="font-size:11px;color:#0f172a;font-weight:bold;margin-bottom:6px;">文策</div>'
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

    def extract_structured_json(self, text):
        if not text:
            return None
        for start_match in re.finditer(r'[\{\[]', text):
            try:
                payload, _ = json.JSONDecoder().raw_decode(text[start_match.start():])
                return payload
            except json.JSONDecodeError:
                continue
        return None

    def should_show_structured_output(self, structured_data):
        if not structured_data:
            return False
        if not getattr(self, '_last_user_query', None):
            return False
        return bool(re.search(r'提取|关键数据|结构化|JSON|表格|指标|数据|对比', self._last_user_query))

    def show_structured_output(self, data):
        html_content = self.build_structured_html(data)
        dialog = StructuredDataDialog(self, html_content)
        dialog.exec()

    def build_structured_html(self, data):
        if isinstance(data, list) and data and all(isinstance(item, dict) for item in data):
            headers = sorted({key for item in data for key in item.keys()})
            rows = []
            for item in data:
                cells = [html.escape(str(item.get(header, ''))).replace('\n', '<br>') for header in headers]
                rows.append('<tr>' + ''.join(f'<td style="padding:8px;border:1px solid #e2e8f0;">{cell}</td>' for cell in cells) + '</tr>')
            header_html = ''.join(f'<th style="padding:10px;border:1px solid #e2e8f0;background:#f8fafc;">{html.escape(str(header))}</th>' for header in headers)
            return f'<div style="padding:12px;font-family:Microsoft YaHei,sans-serif;">' \
                   f'<table style="width:100%;border-collapse:collapse;">' \
                   f'<thead><tr>{header_html}</tr></thead>' \
                   f'<tbody>{"".join(rows)}</tbody></table></div>'
        if isinstance(data, dict):
            rows = []
            for key, value in data.items():
                display_value = html.escape(str(value)).replace('\n', '<br>') if not isinstance(value, (dict, list)) else html.escape(json.dumps(value, ensure_ascii=False, indent=2)).replace('\n', '<br>')
                rows.append(f'<tr><td style="padding:8px;border:1px solid #e2e8f0;background:#f8fafc;width:24%;"><b>{html.escape(str(key))}</b></td>'
                            f'<td style="padding:8px;border:1px solid #e2e8f0;">{display_value}</td></tr>')
            return f'<div style="padding:12px;font-family:Microsoft YaHei,sans-serif;">' \
                   f'<table style="width:100%;border-collapse:collapse;">' \
                   f'<tbody>{"".join(rows)}</tbody></table></div>'
        return f'<div style="padding:12px;font-family:Microsoft YaHei,sans-serif;color:#475569;">{html.escape(str(data)).replace("\n", "<br>")}</div>'

    def prompt_stage_ai_output(self, ai_text):
        reply = QMessageBox.question(
            self,
            "文档预设",
            "AI 已生成文档分析内容，是否将其预设到当前文档预览区？\n（此操作不会直接保存文件，保存前您可以继续确认或修改）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.stage_ai_output_into_document(ai_text)

    def stage_ai_output_into_document(self, ai_text):
        if not self.docx_doc.paragraphs:
            return
        self.docx_doc.save_snapshot()
        parts = [p.strip() for p in re.split(r'\n\s*\n', ai_text.strip()) if p.strip()]
        if not parts:
            parts = [ai_text.strip()]
        for part in parts:
            self.docx_doc.paragraphs.append({
                "text": part,
                "style": "Normal",
                "runs": [
                    (
                        part,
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
            })
        self.display_document()
        self.refresh_doc_stats()
        self.add_system_message("AI 输出已预设到文档预览区。请确认后保存。")

    def preview_pending_actions(self):
        if not self.pending_actions:
            QMessageBox.information(self, "提示", "当前没有待处理的编辑指令。")
            return
        html_parts = [
            '<div style="font-family:Microsoft YaHei,sans-serif;color:#0f172a;">',
            '<p style="font-weight:bold;color:#0f172a;margin-bottom:12px;">以下是待应用的编辑指令预览：</p>',
        ]
        for idx, action in enumerate(self.pending_actions, start=1):
            if action.action_type == "replace":
                html_parts.append(
                    f'<div style="margin-bottom:14px;padding:12px;border:1px solid #e2e8f0;border-radius:10px;">'
                    f'<div style="font-size:13px;font-weight:bold;color:#1e3a5f;">{idx}. 替换段落 {action.paragraph_index}</div>'
                    f'<div style="margin-top:8px;color:#475569;"><b>旧内容：</b>{html.escape(action.old_text or "(原始文本)").replace("\n", "<br>")}</div>'
                    f'<div style="margin-top:8px;color:#0f172a;"><b>新内容：</b>{html.escape(action.new_text or "").replace("\n", "<br>")}</div>'
                    '</div>'
                )
            elif action.action_type == "delete":
                html_parts.append(
                    f'<div style="margin-bottom:14px;padding:12px;border:1px solid #e2e8f0;border-radius:10px;">'
                    f'<div style="font-size:13px;font-weight:bold;color:#1e3a5f;">{idx}. 删除段落 {action.paragraph_index}</div>'
                    f'<div style="margin-top:8px;color:#475569;">{html.escape(action.old_text or "(原始文本)").replace("\n", "<br>")}</div>'
                    '</div>'
                )
            else:
                html_parts.append(
                    f'<div style="margin-bottom:14px;padding:12px;border:1px solid #e2e8f0;border-radius:10px;">'
                    f'<div style="font-size:13px;font-weight:bold;color:#1e3a5f;">{idx}. 插入段落 {action.paragraph_index}</div>'
                    f'<div style="margin-top:8px;color:#0f172a;">{html.escape(action.text or "").replace("\n", "<br>")}</div>'
                    '</div>'
                )
        html_parts.append("</div>")
        preview = DiffPreviewDialog(self, "".join(html_parts))
        preview.exec()

    def clear_chat_display(self):
        self.chat_display.setHtml("")

    def cancel_request(self):
        if not getattr(self, 'worker', None) or not self.worker.isRunning():
            self.update_status("当前没有正在进行的请求")
            return
        self.worker.requestInterruption()
        try:
            if self.worker.isRunning():
                self.worker.terminate()
                self.worker.wait(100)
        except Exception:
            pass
        self.worker = None
        self.set_request_busy(False)
        self.add_system_message("已取消当前请求")
        self.update_status("当前请求已取消")

    def preview_pending_actions(self):
        if not self.pending_actions:
            QMessageBox.information(self, "提示", "当前没有待处理的编辑指令。")
            return
        html_parts = [
            '<div style="font-family:Microsoft YaHei,sans-serif;color:#0f172a;">',
            '<p style="font-weight:bold;color:#0f172a;margin-bottom:12px;">以下是待应用的编辑指令预览：</p>',
        ]
        for idx, action in enumerate(self.pending_actions, start=1):
            if action.action_type == "replace":
                html_parts.append(
                    f'<div style="margin-bottom:14px;padding:12px;border:1px solid #e2e8f0;border-radius:10px;">'
                    f'<div style="font-size:13px;font-weight:bold;color:#1e3a5f;">{idx}. 替换段落 {action.paragraph_index}</div>'
                    f'<div style="margin-top:8px;color:#475569;"><b>旧内容：</b>{html.escape(action.old_text or "(原始文本)").replace("\n", "<br>")}</div>'
                    f'<div style="margin-top:8px;color:#0f172a;"><b>新内容：</b>{html.escape(action.new_text or "").replace("\n", "<br>")}</div>'
                    '</div>'
                )
            elif action.action_type == "delete":
                html_parts.append(
                    f'<div style="margin-bottom:14px;padding:12px;border:1px solid #e2e8f0;border-radius:10px;">'
                    f'<div style="font-size:13px;font-weight:bold;color:#1e3a5f;">{idx}. 删除段落 {action.paragraph_index}</div>'
                    f'<div style="margin-top:8px;color:#475569;">{html.escape(action.old_text or "(原始文本)").replace("\n", "<br>")}</div>'
                    '</div>'
                )
            else:
                html_parts.append(
                    f'<div style="margin-bottom:14px;padding:12px;border:1px solid #e2e8f0;border-radius:10px;">'
                    f'<div style="font-size:13px;font-weight:bold;color:#1e3a5f;">{idx}. 插入段落 {action.paragraph_index}</div>'
                    f'<div style="margin-top:8px;color:#0f172a;">{html.escape(action.text or "").replace("\n", "<br>")}</div>'
                    '</div>'
                )
        html_parts.append("</div>")
        preview = DiffPreviewDialog(self, "".join(html_parts))
        preview.exec()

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
        self.incognito_action.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogYesButton) if checked else self.style().standardIcon(QStyle.StandardPixmap.SP_BrowserStop))

    def refresh_session_list(self):
        if not hasattr(self, 'session_list_widget'):
            return
        self.session_list_widget.clear()
        sessions = self.chat_history.list_saved_sessions()
        for s in sessions:
            item = QListWidgetItem(f"[{s['created_at'][:16]}] {s['doc_name']} ({s['message_count']}条)")
            item.setData(Qt.ItemDataRole.UserRole, s['filepath'])
            self.session_list_widget.addItem(item)

    def render_chat_entry(self, role, text):
        if role == "user":
            self.add_user_message(text)
        elif role == "assistant":
            self.add_assistant_message(text)
        else:
            self.add_system_message(text)

    def load_selected_session(self):
        item = self.session_list_widget.currentItem()
        if not item:
            return
        filepath = item.data(Qt.ItemDataRole.UserRole)
        session = self.chat_history.load_session(filepath)
        if session:
            self.clear_chat_display()
            for entry in session.get("display_log", []):
                self.render_chat_entry(entry.get("role", "system"), entry.get("text", ""))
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
        dialog = PendingActionsDialog(self, self.pending_actions)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        selected_actions = dialog.get_selected_actions()
        if not selected_actions:
            QMessageBox.information(self, "提示", "未选中任何修改，已取消应用。")
            return
        applied = 0
        failed = 0
        applied_actions = []
        for action in selected_actions:
            if self.docx_doc.apply_edit(action):
                applied += 1
                applied_actions.append(action)
            else:
                failed += 1
        self.pending_actions = [a for a in self.pending_actions if a not in applied_actions]
        self.pending_count_label.setText(f"待处理: {len(self.pending_actions)}")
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

    def export_document_pdf(self):
        if not self.docx_doc.paragraphs:
            QMessageBox.information(self, "提示", "请先上传或加载文档后再导出PDF。")
            return
        default_name = os.path.splitext(self.docx_doc.file_name or "document")[0] + ".pdf"
        file_path, _ = QFileDialog.getSaveFileName(self, "导出文档为 PDF", os.path.join(EXPORT_DIR, default_name), "PDF 文件 (*.pdf)")
        if not file_path:
            return
        if not file_path.lower().endswith('.pdf'):
            file_path += '.pdf'
        temp_docx = os.path.join(tempfile.gettempdir(), f"export_temp_{int(time.time())}.docx")
        if not self.docx_doc.save_as(temp_docx):
            QMessageBox.critical(self, "错误", "文档导出 PDF 失败：无法保存中间 DOCX 文件。")
            return
        if self._convert_docx_to_pdf(temp_docx, file_path):
            self.update_status(f"文档已导出为 PDF：{file_path}")
            self.add_system_message(f"文档已导出为 PDF：{file_path}")
        else:
            QMessageBox.warning(self, "提示", "目前无法直接导出 PDF。请安装 docx2pdf 或在 Windows 上安装 pywin32。")

    def _convert_docx_to_pdf(self, docx_path, pdf_path):
        try:
            import docx2pdf
            docx2pdf.convert(docx_path, pdf_path)
            return True
        except Exception:
            pass
        if os.name == 'nt':
            try:
                import comtypes.client
                word = comtypes.client.CreateObject('Word.Application')
                word.Visible = False
                doc = word.Documents.Open(docx_path)
                wdFormatPDF = 17
                doc.SaveAs(pdf_path, FileFormat=wdFormatPDF)
                doc.Close(False)
                word.Quit()
                return True
            except Exception:
                pass
        return False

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
                    self.render_chat_entry(entry.get("role", "system"), entry.get("text", ""))
                self.update_status("历史对话已加载")

    def select_local_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "选择本地文件", os.path.expanduser("~"), "所有文件 (*.*)")
        if not file_path:
            return
        self.add_system_message(f"已选择本地文件：{file_path}")
        file_text = self.read_local_file_text(file_path)
        if file_text is None:
            self.add_system_message("无法读取该文件内容，已将文件路径插入对话。")
            self.chat_input.setPlainText(f"请参考本地文件路径并回答用户问题：\n文件路径：{file_path}\n文件名：{os.path.basename(file_path)}")
            self.update_status("本地文件路径已插入对话")
            return
        snippet = file_text[:3800]
        if len(file_text) > 3800:
            snippet += "\n\n[文件内容已截断，原始文件更大。]"
        self.chat_input.setPlainText(
            f"请参考以下本地文件内容作为上下文，然后回答我的问题：\n文件路径：{file_path}\n文件名：{os.path.basename(file_path)}\n\n{snippet}"
        )
        self.update_status("本地文件内容已加载到输入框")

    def read_local_file_text(self, file_path):
        try:
            ext = os.path.splitext(file_path)[1].lower()
            if ext in (".txt", ".md", ".json", ".csv", ".py", ".html", ".htm", ".xml", ".log", ".ini", ".yaml", ".yml", ".cfg", ".tex"):
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()
            if ext == ".docx":
                doc = DocxDocument()
                doc.load(file_path)
                return doc.get_full_text()
            if ext == ".pptx":
                try:
                    from pptx import Presentation
                    presentation = Presentation(file_path)
                    lines = []
                    for slide in presentation.slides:
                        for shape in slide.shapes:
                            if hasattr(shape, "text") and shape.text:
                                lines.append(shape.text)
                    return "\n".join(lines)
                except Exception:
                    return None
            if os.path.getsize(file_path) <= 1024 * 1024:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()
        except Exception:
            pass
        return None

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
            if hasattr(self, 'model_label'):
                self.model_label.setText(f"  {self.model}  ")
            save_app_config({
                "api_key": self.api_key,
                "model": self.model,
                "use_local_model": self.use_local_model,
                "local_model_dir": self.local_model_dir,
            })
            self.update_status(f"设置已更新 - 模型: {self.model}, 温度: {self.temperature:.1f}, 调用: {'本地模型' if self.use_local_model else 'OpenAI API'}")

    def closeEvent(self, event):
        if not self.incognito_mode:
            self.chat_history.save_to_file()
        else:
            logger.info("无痕对话模式下关闭窗口，不保存历史")
        event.accept()
