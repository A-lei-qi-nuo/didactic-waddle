import os
import sys
import json
import re
from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QComboBox,
    QListWidget,
    QListWidgetItem,
    QTextEdit,
    QStatusBar,
    QSizePolicy,
    QMessageBox,
    QInputDialog,
    QMenu,
)
from PyQt6.QtGui import QFont, QColor, QKeySequence, QShortcut, QPalette
from PyQt6.QtCore import Qt

from api_worker import ApiWorker
from document_handler import DocxDocument, parse_edit_actions
from history_manager import ChatHistory
from task_manager import TaskItem
from ui_dialogs import HistoryDialog, SettingsDialog
from ui_toolbar import create_toolbar
from ui_panels import create_left_panel, create_center_panel, create_right_panel
from ui_doc_area import DocAreaMixin
from ui_chat_area import ChatAreaMixin
from utils import APP_DIR, EXPORT_DIR, MODEL_NAME, SYSTEM_PROMPT, load_app_config, save_app_config, load_knowledge_base, save_knowledge_base, logger, MEMORY_DIR, load_tasks, save_tasks

THEME_STYLE = """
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


class DocEditAgentWindow(QMainWindow, DocAreaMixin, ChatAreaMixin):
    send_btn: QPushButton
    apply_pending_btn: QPushButton
    task_input: QLineEdit
    filter_combo: QComboBox
    task_list: QListWidget
    task_stats_label: QLabel
    chat_input: QTextEdit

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
        self.knowledge_base = load_knowledge_base()
        self.incognito_mode = False
        self.incognito_history = []
        self.tasks = load_tasks()
        self.chat_history = ChatHistory()
        self.worker = None
        self.pending_actions = []
        self.memory_enabled = True
        self._streaming_position = None
        self._streaming_text = ""
        self._streaming_raw = ""
        self.memory_dir = MEMORY_DIR

        self.init_ui()
        self.apply_global_style()
        self.setup_shortcuts()
        self.chat_history.new_session()
        self.show_welcome_screen()
        self.refresh_session_list()

        if not self.api_key:
            self.update_status("未配置API Key，API请求将无法执行。请在设置中配置。")
        else:
            self.update_status("就绪 - 上传DOCX文档，开始智能编辑")

    def init_ui(self):
        central = QWidget()
        central.setObjectName("mainCentralWidget")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)

        toolbar = create_toolbar(self)
        main_layout.addWidget(toolbar)

        self.find_bar = QFrame()
        self.find_bar.setObjectName("findBar")
        self.find_bar.setVisible(False)
        find_layout = QHBoxLayout(self.find_bar)
        find_layout.setContentsMargins(12, 2, 12, 2)
        find_layout.addWidget(QLabel("查找:"))
        self.find_input = QLineEdit()
        self.find_input.setObjectName("findInput")
        self.find_input.setPlaceholderText("输入关键词...")
        self.find_input.returnPressed.connect(self.find_in_doc)
        find_layout.addWidget(self.find_input)
        find_btn = QPushButton("查找")
        find_btn.setObjectName("findBtn")
        find_btn.clicked.connect(self.find_in_doc)
        find_layout.addWidget(find_btn)
        find_layout.addWidget(QLabel("替换:"))
        self.replace_input = QLineEdit()
        self.replace_input.setObjectName("replaceInput")
        self.replace_input.setPlaceholderText("替换为...")
        find_layout.addWidget(self.replace_input)
        replace_btn = QPushButton("替换")
        replace_btn.setObjectName("replaceBtn")
        replace_btn.clicked.connect(self.replace_in_doc)
        find_layout.addWidget(replace_btn)
        all_replace_btn = QPushButton("全部替换")
        all_replace_btn.setObjectName("allReplaceBtn")
        all_replace_btn.clicked.connect(self.replace_all_in_doc)
        find_layout.addWidget(all_replace_btn)
        close_find = QPushButton("X")
        close_find.setObjectName("closeFindBtn")
        close_find.setFixedSize(24, 24)
        close_find.clicked.connect(lambda: self.find_bar.setVisible(False))
        find_layout.addWidget(close_find)
        main_layout.addWidget(self.find_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)
        splitter.addWidget(create_left_panel(self))
        splitter.addWidget(create_center_panel(self))
        splitter.addWidget(create_right_panel(self))
        splitter.setSizes([260, 700, 400])
        main_layout.addWidget(splitter, stretch=1)

        self.status_bar = QStatusBar()
        self.status_bar.setObjectName("statusBar")
        self.setStatusBar(self.status_bar)

    def apply_global_style(self):
        theme_path = os.path.join(APP_DIR, "theme.qss")
        if os.path.exists(theme_path):
            try:
                with open(theme_path, "r", encoding="utf-8") as f:
                    self.setStyleSheet(f.read())
                return
            except Exception:
                pass
        self.setStyleSheet(THEME_STYLE)

    def persist_tasks(self):
        try:
            save_tasks(self.tasks)
        except Exception as e:
            logger.warning("保存任务失败: %s", str(e))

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
        self.persist_tasks()

    def show_task_context_menu(self, pos):
        item = self.task_list.itemAt(pos)
        if not item:
            return
        task_id = item.data(Qt.ItemDataRole.UserRole)
        task = next((t for t in self.tasks if t.id == task_id), None)
        if not task:
            return
        menu = QMenu(self)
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
                self.persist_tasks()

    def send_task_to_agent(self, task):
        prompt = task.name
        if task.description:
            prompt += f"。任务描述：{task.description}"
        self.chat_input.setPlainText(prompt)
        task.status = "in_progress"
        self.refresh_task_list()
        self.persist_tasks()
        self.send_message()

    def clear_completed_tasks(self):
        self.tasks = [t for t in self.tasks if t.status != "completed"]
        self.refresh_task_list()
        self.persist_tasks()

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


def main():
    app = QApplication([])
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
    return sys.exit(app.exec())


if __name__ == "__main__":
    main()