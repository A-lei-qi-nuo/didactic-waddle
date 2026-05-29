import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QScrollArea, QSlider, QVBoxLayout, QCheckBox, QTextBrowser, QWidget,
)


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
        api_layout = QGridLayout(api_group)
        api_layout.addWidget(QLabel("API Key:"), 0, 0)
        self.api_key_input = QLineEdit(api_key)
        self.api_key_input.setObjectName("apiKeyInput")
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        api_layout.addWidget(self.api_key_input, 0, 1)
        api_layout.addWidget(QLabel("模型:"), 1, 0)
        self.model_input = QLineEdit(model)
        self.model_input.setObjectName("modelInput")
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
        local_layout = QGridLayout(local_group)
        self.local_model_checkbox = QCheckBox("启用本地模型调用")
        self.local_model_checkbox.setChecked(use_local_model)
        local_layout.addWidget(self.local_model_checkbox, 0, 0, 1, 2)
        local_layout.addWidget(QLabel("本地模型目录:"), 1, 0)
        self.local_model_path_input = QLineEdit(local_model_dir)
        self.local_model_path_input.setObjectName("localModelPathInput")
        local_layout.addWidget(self.local_model_path_input, 1, 1)
        browse_btn = QPushButton("浏览")
        browse_btn.setObjectName("settingsBrowseBtn")
        browse_btn.clicked.connect(self.select_local_model_dir)
        browse_btn.setFixedWidth(60)
        local_layout.addWidget(browse_btn, 1, 2)

        layout.addWidget(local_group)
        layout.addWidget(api_group)

        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("确定")
        ok_btn.setObjectName("settingsOkBtn")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("settingsCancelBtn")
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
        folder = QFileDialog.getExistingDirectory(self, "选择本地模型目录", self.local_model_path_input.text() or os.getcwd())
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
        hint.setObjectName("historyHintLabel")
        layout.addWidget(hint)
        self.session_list = QListWidget()
        self.session_list.setObjectName("sessionHistoryList")
        self.session_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.session_list.setDragEnabled(True)
        self.session_list.setAcceptDrops(True)
        self.session_list.setDropIndicatorShown(True)
        self.session_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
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
        load_btn.setObjectName("historyLoadBtn")
        load_btn.clicked.connect(self.load_selected)
        select_all_btn = QPushButton("全选")
        select_all_btn.setObjectName("historySelectAllBtn")
        select_all_btn.clicked.connect(lambda: self.session_list.selectAll())
        del_btn = QPushButton("删除选中")
        del_btn.setObjectName("historyDeleteBtn")
        del_btn.clicked.connect(self.delete_selected)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("historyCloseBtn")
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


class DiffPreviewDialog(QDialog):
    def __init__(self, parent=None, diff_html=""):
        super().__init__(parent)
        self.setWindowTitle("编辑指令预览")
        self.setMinimumSize(620, 420)
        self.init_ui(diff_html)

    def init_ui(self, diff_html):
        layout = QVBoxLayout(self)
        title = QLabel("请在应用修改前先确认生成的编辑指令：")
        title.setObjectName("diffPreviewTitle")
        layout.addWidget(title)

        self.diff_browser = QTextBrowser()
        self.diff_browser.setObjectName("diffBrowser")
        self.diff_browser.setReadOnly(True)
        self.diff_browser.setHtml(diff_html)
        layout.addWidget(self.diff_browser, stretch=1)

        btn_layout = QHBoxLayout()
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("diffCloseBtn")
        close_btn.clicked.connect(self.accept)
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)


class StructuredDataDialog(QDialog):
    def __init__(self, parent=None, html_content=""):
        super().__init__(parent)
        self.setWindowTitle("结构化数据预览")
        self.setMinimumSize(720, 480)
        self.init_ui(html_content)

    def init_ui(self, html_content):
        layout = QVBoxLayout(self)
        title = QLabel("AI 已识别到结构化数据：")
        title.setObjectName("structuredDataTitle")
        layout.addWidget(title)

        self.data_browser = QTextBrowser()
        self.data_browser.setObjectName("structuredDataBrowser")
        self.data_browser.setReadOnly(True)
        self.data_browser.setHtml(html_content)
        layout.addWidget(self.data_browser, stretch=1)

        btn_layout = QHBoxLayout()
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("structuredDataCloseBtn")
        close_btn.clicked.connect(self.accept)
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)


class PendingActionsDialog(QDialog):
    def __init__(self, parent=None, pending_actions=None):
        super().__init__(parent)
        self.setWindowTitle("选择要应用的修改")
        self.setMinimumSize(620, 480)
        self.pending_actions = pending_actions or []
        self.checkboxes = []
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        title = QLabel("请选择要应用的编辑指令：")
        title.setObjectName("pendingActionsTitle")
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setSpacing(8)
        for idx, action in enumerate(self.pending_actions, start=1):
            line = QCheckBox(self._format_action_text(idx, action))
            line.setChecked(True)
            wrap_func = getattr(line, 'setWordWrap', None)
            if callable(wrap_func):
                wrap_func(True)
            self.checkboxes.append((line, action))
            container_layout.addWidget(line)
        container_layout.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll, stretch=1)

        btn_layout = QHBoxLayout()
        select_all_btn = QPushButton("全选")
        select_all_btn.clicked.connect(self.select_all)
        btn_layout.addWidget(select_all_btn)
        deselect_all_btn = QPushButton("反选")
        deselect_all_btn.clicked.connect(self.toggle_selection)
        btn_layout.addWidget(deselect_all_btn)
        btn_layout.addStretch()
        ok_btn = QPushButton("应用选中")
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

    def _format_action_text(self, idx, action):
        if action.action_type == "replace":
            return f"{idx}. 替换段落 {action.paragraph_index}：{action.old_text[:80]} → {action.new_text[:80]}"
        if action.action_type == "delete":
            return f"{idx}. 删除段落 {action.paragraph_index}：{action.old_text[:100]}"
        return f"{idx}. 插入段落 {action.paragraph_index}：{action.text[:100]}"

    def select_all(self):
        for cb, _ in self.checkboxes:
            cb.setChecked(True)

    def toggle_selection(self):
        for cb, _ in self.checkboxes:
            cb.setChecked(not cb.isChecked())

    def get_selected_actions(self):
        return [action for cb, action in self.checkboxes if cb.isChecked()]


class KnowledgeBaseDialog(QDialog):
    def __init__(self, parent=None, knowledge_base=None):
        super().__init__(parent)
        self.setWindowTitle("知识库管理")
        self.setMinimumSize(640, 480)
        self.knowledge_base = list(knowledge_base) if knowledge_base is not None else []
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        title = QLabel("已导入的知识库文件")
        title.setObjectName("knowledgeManagerTitle")
        layout.addWidget(title)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("knowledgeBaseList")
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list_widget.currentRowChanged.connect(self.update_preview)
        layout.addWidget(self.list_widget, stretch=1)

        preview_label = QLabel("内容预览")
        layout.addWidget(preview_label)

        self.preview_browser = QTextBrowser()
        self.preview_browser.setObjectName("knowledgePreview")
        self.preview_browser.setReadOnly(True)
        layout.addWidget(self.preview_browser, stretch=1)

        btn_layout = QHBoxLayout()
        remove_btn = QPushButton("移除选中")
        remove_btn.setObjectName("knowledgeRemoveBtn")
        remove_btn.clicked.connect(self.remove_selected)
        btn_layout.addWidget(remove_btn)

        clear_btn = QPushButton("清空知识库")
        clear_btn.setObjectName("knowledgeClearBtn")
        clear_btn.clicked.connect(self.clear_all)
        btn_layout.addWidget(clear_btn)

        btn_layout.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("knowledgeCloseBtn")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

        self.populate_list()

    def populate_list(self):
        self.list_widget.clear()
        for item in self.knowledge_base:
            widget_item = QListWidgetItem(item.get("file_name", "未知文件"))
            widget_item.setData(Qt.ItemDataRole.UserRole, item)
            self.list_widget.addItem(widget_item)
        self.update_preview(self.list_widget.currentRow())

    def update_preview(self, row):
        if row < 0 or row >= len(self.knowledge_base):
            self.preview_browser.clear()
            return
        item = self.knowledge_base[row]
        content = item.get("content", "")
        self.preview_browser.setPlainText(content[:15000])

    def remove_selected(self):
        row = self.list_widget.currentRow()
        if row < 0:
            return
        item = self.knowledge_base[row]
        reply = QMessageBox.question(self, "确认移除", f"确定要移除知识库文件：{item.get('file_name', '未知')}？",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.knowledge_base.pop(row)
        self.populate_list()

    def clear_all(self):
        if not self.knowledge_base:
            return
        reply = QMessageBox.question(self, "确认清空", "确定要清空所有已导入的知识库吗？",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.knowledge_base.clear()
        self.populate_list()
