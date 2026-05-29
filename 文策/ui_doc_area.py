import os
import json
import re
import copy
from typing import Any, cast
from docx import Document
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QInputDialog, QListWidgetItem, QMenu, QWidget
from PyQt6.QtGui import QTextCursor

from ui_dialogs import KnowledgeBaseDialog
from utils import VERSIONS_DIR, EXPORT_DIR, MEMORY_DIR, logger, save_knowledge_base, extract_pptx_content


class DocAreaMixin:
    docx_doc: Any
    doc_display: Any
    para_count_label: Any
    stats_display: Any
    version_list: Any
    doc_name_label: Any
    knowledge_label: Any
    memory_label: Any
    knowledge_base: Any
    find_bar: Any
    find_input: Any
    replace_input: Any
    chat_history: Any
    update_status: Any
    add_system_message: Any
    clear_chat_display: Any

    def upload_docx(self):
        file_path, _ = QFileDialog.getOpenFileName(cast(QWidget, self), "上传DOCX文档", "", "DOCX文件 (*.docx);;所有文件 (*)")
        if file_path:
            self.upload_docx_from_path(file_path)

    def upload_docx_from_path(self, file_path):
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
        except FileNotFoundError:
            QMessageBox.critical(cast(QWidget, self), "错误", "文件未找到，请检查路径。")
        except PermissionError:
            QMessageBox.critical(cast(QWidget, self), "错误", "无权限访问该文件，请检查权限。")
        except Exception as e:
            logger.error("加载文档失败: %s", str(e))
            QMessageBox.critical(cast(QWidget, self), "错误", f"加载文档失败：{str(e)}")

    def import_knowledge_base(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            cast(QWidget, self), "导入知识库文件", "",
            "PPTX 文件 (*.pptx);;DOCX 文件 (*.docx);;文本文件 (*.txt);;所有文件 (*.*)")
        if not file_paths:
            return
        imported = 0
        for file_path in file_paths:
            if not os.path.exists(file_path):
                continue
            file_name = os.path.basename(file_path)
            content = ""
            try:
                if file_path.lower().endswith('.docx'):
                    doc = Document(file_path)
                    content = '\n'.join([p.text for p in doc.paragraphs if p.text.strip()])
                elif file_path.lower().endswith('.pptx'):
                    content = extract_pptx_content(file_path)
                else:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
            except UnicodeDecodeError:
                try:
                    with open(file_path, 'r', encoding='gbk', errors='ignore') as f:
                        content = f.read()
                except Exception:
                    content = ''
            except FileNotFoundError:
                continue
            except PermissionError:
                continue
            except Exception:
                content = ''
            if content.strip():
                if file_path.lower().endswith('.docx'):
                    file_type = 'docx'
                elif file_path.lower().endswith('.pptx'):
                    file_type = 'pptx'
                else:
                    file_type = 'txt'
                self.knowledge_base.append({
                    'file_path': file_path,
                    'file_name': file_name,
                    'file_type': file_type,
                    'content': content,
                })
                imported += 1
        if imported > 0:
            self.knowledge_label.setText(f"  知识库: {len(self.knowledge_base)}")
            self.add_system_message(f"已导入 {imported} 个知识库文件。")
            self.update_status(f"知识库导入完成：{imported} 个文件")
            save_knowledge_base(self.knowledge_base)
        else:
            QMessageBox.information(cast(QWidget, self), "提示", "未能导入任何文件，请检查文件格式。")

    def open_knowledge_manager(self):
        dialog = KnowledgeBaseDialog(cast(QWidget, self), self.knowledge_base)
        if dialog.exec():
            self.knowledge_base = dialog.knowledge_base
            self.knowledge_label.setText(f"  知识库: {len(self.knowledge_base)}")
            self.update_status("已更新知识库管理")
            save_knowledge_base(self.knowledge_base)

    def get_knowledge_base_text(self):
        if not self.knowledge_base:
            return ""
        combined = '\n\n'.join([item['content'] for item in self.knowledge_base])
        return combined[:6000]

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
            reply = QMessageBox.question(cast(QWidget, self), "保存文档", "当前文档没有原始文件路径，是否另存为新文件？",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.save_document_as()
            return
        if self.docx_doc.save():
            self.update_status(f"文档已保存: {self.docx_doc.file_name}")
            logger.info("文档保存成功: %s", self.docx_doc.file_path)
        else:
            QMessageBox.critical(cast(QWidget, self), "错误", "文档保存失败，请检查文件权限或路径。")

    def save_document_as(self):
        if not self.docx_doc.paragraphs:
            QMessageBox.information(cast(QWidget, self), "提示", "请先上传文档")
            return
        file_path, _ = QFileDialog.getSaveFileName(cast(QWidget, self), "另存为", "", "DOCX文件 (*.docx)")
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
                QMessageBox.critical(cast(QWidget, self), "错误", "文档另存为失败，请检查目标路径。")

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
            self.docx_doc.paragraphs = [
                {
                    "text": para_text,
                    "style": "Normal",
                    "runs": [
                        (
                            para_text,
                            {"bold": False, "italic": False, "underline": False, "font_name": None, "font_size": None, "font_color": None},
                        )
                    ],
                }
                for para_text in paragraphs
            ]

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
            QMessageBox.information(cast(QWidget, self), "提示", "没有可重置的文档")
            return
        reply = QMessageBox.question(cast(QWidget, self), "确认重置", "确定要重置文档到初始状态吗？所有修改将丢失。",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.docx_doc.paragraphs = copy.deepcopy(self.docx_doc.original_paragraphs)
            self.docx_doc.edit_history.clear()
            self.display_document()
            self.update_status("文档已重置到初始状态")

    def save_version_snapshot(self):
        if not self.docx_doc.paragraphs:
            QMessageBox.information(cast(QWidget, self), "提示", "请先上传文档")
            return
        label, ok = QInputDialog.getText(cast(QWidget, self), "版本快照", "输入版本标签（可选）:")
        version = self.docx_doc.save_version(label if ok else "")
        item = QListWidgetItem(f"[{version['label']}] {version['timestamp'][:16]} | 编辑{version['edit_count']}次")
        self.version_list.addItem(item)
        self.update_status(f"版本快照已保存: {version['label']}")

    def show_version_context_menu(self, pos):
        item = self.version_list.itemAt(pos)
        if not item:
            return
        menu = QMenu(cast(QWidget, self))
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
            self.doc_display.setPlainText(text.replace(keyword, replacement))
            self.update_status(f"已替换 {count} 处")
        else:
            self.update_status("未找到匹配内容")
