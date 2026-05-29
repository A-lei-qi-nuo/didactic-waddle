import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel,
    QListWidget, QListWidgetItem, QLineEdit, QPushButton,
    QComboBox, QTextBrowser, QFrame, QAbstractItemView,
    QTextEdit, QMenu, QFormLayout
)
from PyQt6.QtGui import QColor, QFont, QAction
from PyQt6.QtCore import Qt, QEvent

from task_manager import TaskItem
from utils import AVAILABLE_MODELS, MEMORY_DIR


def create_left_panel(window):
    panel = QWidget()
    panel.setObjectName("leftPanel")
    panel.setMaximumWidth(360)
    panel.setMinimumWidth(220)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(10, 10, 10, 10)
    layout.setSpacing(10)

    tabs = QTabWidget()
    tabs.setObjectName("sideTabs")

    session_tab = QWidget()
    session_layout = QVBoxLayout(session_tab)
    session_layout.setContentsMargins(4, 4, 4, 4)
    session_layout.setSpacing(4)
    session_layout.addWidget(QLabel("会话列表"))

    window.session_list_widget = QListWidget()
    window.session_list_widget.setObjectName("sessionListWidget")
    window.session_list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    window.session_list_widget.setDragEnabled(True)
    window.session_list_widget.setAcceptDrops(True)
    window.session_list_widget.setDropIndicatorShown(True)
    window.session_list_widget.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
    window.session_list_widget.itemDoubleClicked.connect(window.load_selected_session)
    session_layout.addWidget(window.session_list_widget, stretch=1)

    session_btn_layout = QHBoxLayout()
    new_session_btn = QPushButton("新对话")
    new_session_btn.setObjectName("newSessionBtn")
    new_session_btn.clicked.connect(window.new_chat_session)
    session_btn_layout.addWidget(new_session_btn)

    load_session_btn = QPushButton("加载")
    load_session_btn.setObjectName("loadSessionBtn")
    load_session_btn.clicked.connect(window.load_selected_session)
    session_btn_layout.addWidget(load_session_btn)

    delete_session_btn = QPushButton("删除")
    delete_session_btn.setObjectName("deleteSessionBtn")
    delete_session_btn.clicked.connect(window.delete_selected_session)
    session_btn_layout.addWidget(delete_session_btn)

    select_all_btn = QPushButton("全选")
    select_all_btn.setObjectName("selectAllSessionsBtn")
    select_all_btn.clicked.connect(lambda: window.session_list_widget.selectAll())
    session_btn_layout.addWidget(select_all_btn)
    session_layout.addLayout(session_btn_layout)
    tabs.addTab(session_tab, "会话")

    task_tab = QWidget()
    task_layout = QVBoxLayout(task_tab)
    task_layout.setContentsMargins(4, 4, 4, 4)
    task_layout.setSpacing(4)

    add_layout = QHBoxLayout()
    window.task_input = QLineEdit()
    window.task_input.setObjectName("taskInput")
    window.task_input.setPlaceholderText("输入新任务...")
    window.task_input.returnPressed.connect(window.add_task)
    add_layout.addWidget(window.task_input, stretch=1)

    add_btn = QPushButton("+")
    add_btn.setObjectName("addTaskBtn")
    add_btn.setFixedSize(30, 30)
    add_btn.clicked.connect(window.add_task)
    add_layout.addWidget(add_btn)
    task_layout.addLayout(add_layout)

    filter_layout = QHBoxLayout()
    window.filter_combo = QComboBox()
    window.filter_combo.setObjectName("taskFilterCombo")
    window.filter_combo.addItems(["全部", "待处理", "进行中", "已完成"])
    window.filter_combo.currentTextChanged.connect(window.refresh_task_list)
    filter_layout.addWidget(window.filter_combo)
    filter_layout.addStretch()
    task_layout.addLayout(filter_layout)

    window.task_list = QListWidget()
    window.task_list.setObjectName("taskList")
    window.task_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    window.task_list.customContextMenuRequested.connect(window.show_task_context_menu)
    window.task_list.itemDoubleClicked.connect(window.edit_task_name)
    task_layout.addWidget(window.task_list, stretch=1)

    window.task_stats_label = QLabel("任务: 0 | 待0 | 进行0 | 完0")
    window.task_stats_label.setObjectName("taskStatsLabel")
    task_layout.addWidget(window.task_stats_label)

    action_layout = QHBoxLayout()
    clear_btn = QPushButton("清除已完成")
    clear_btn.setObjectName("clearCompletedTasksBtn")
    clear_btn.clicked.connect(window.clear_completed_tasks)
    action_layout.addWidget(clear_btn)

    auto_btn = QPushButton("AI生成")
    auto_btn.setObjectName("aiGenerateTasksBtn")
    auto_btn.clicked.connect(window.ai_generate_tasks)
    action_layout.addWidget(auto_btn)
    task_layout.addLayout(action_layout)
    tabs.addTab(task_tab, "任务")

    version_tab = QWidget()
    version_layout = QVBoxLayout(version_tab)
    version_layout.setContentsMargins(4, 4, 4, 4)
    version_layout.setSpacing(4)
    version_layout.addWidget(QLabel("版本快照"))

    window.version_list = QListWidget()
    window.version_list.setObjectName("versionList")
    window.version_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    window.version_list.customContextMenuRequested.connect(window.show_version_context_menu)
    version_layout.addWidget(window.version_list, stretch=1)

    snap_btn = QPushButton("保存当前快照")
    snap_btn.setObjectName("saveSnapshotBtn")
    snap_btn.clicked.connect(window.save_version_snapshot)
    version_layout.addWidget(snap_btn)
    tabs.addTab(version_tab, "版本")

    stats_tab = QWidget()
    stats_layout = QVBoxLayout(stats_tab)
    stats_layout.setContentsMargins(8, 8, 8, 8)
    stats_layout.setSpacing(6)
    window.stats_display = QTextBrowser()
    window.stats_display.setObjectName("statsDisplay")
    window.stats_display.setHtml("<p style='color:#94a3b8;text-align:center;padding:40px;'>上传文档后显示统计信息</p>")
    stats_layout.addWidget(window.stats_display)

    refresh_btn = QPushButton("刷新统计")
    refresh_btn.setObjectName("refreshStatsBtn")
    refresh_btn.clicked.connect(window.refresh_doc_stats)
    stats_layout.addWidget(refresh_btn)
    tabs.addTab(stats_tab, "统计")

    layout.addWidget(tabs)
    return panel


def create_center_panel(window):
    panel = QWidget()
    panel.setObjectName("centerPanel")
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(10, 10, 10, 10)
    layout.setSpacing(12)

    doc_header = QHBoxLayout()
    doc_title = QLabel("文档编辑区")
    doc_title.setObjectName("docTitleLabel")
    doc_title.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Bold))
    doc_header.addWidget(doc_title)
    doc_header.addStretch()

    window.para_count_label = QLabel("")
    window.para_count_label.setObjectName("paraCountLabel")
    doc_header.addWidget(window.para_count_label)
    layout.addLayout(doc_header)

    upload_area = QFrame()
    upload_area.setObjectName("uploadArea")
    upload_area.setAcceptDrops(True)
    upload_area.installEventFilter(window)
    window.upload_area = upload_area
    upload_layout = QHBoxLayout(upload_area)
    upload_layout.setContentsMargins(10, 4, 10, 4)

    upload_btn = QPushButton("上传DOCX文档")
    upload_btn.setObjectName("uploadDocxBtn")
    upload_btn.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Bold))
    upload_btn.clicked.connect(window.upload_docx)
    upload_layout.addWidget(upload_btn)

    hint = QLabel("或将.docx文件拖放到此处")
    hint.setObjectName("uploadHintLabel")
    upload_layout.addWidget(hint)
    upload_layout.addStretch()
    layout.addWidget(upload_area)

    window.doc_display = QTextEdit()
    window.doc_display.setObjectName("docDisplay")
    window.doc_display.setReadOnly(False)
    window.doc_display.setFont(QFont("Microsoft YaHei", 11))
    window.doc_display.setAcceptRichText(True)
    window.doc_display.setPlaceholderText("文档内容将在此显示...\n\n可选上传DOCX文档，右侧对话区也可直接专注于写作与问答。")
    layout.addWidget(window.doc_display, stretch=1)

    edit_bar = QHBoxLayout()
    window.apply_pending_btn = QPushButton("应用修改")
    window.apply_pending_btn.setObjectName("applyPendingBtn")
    window.apply_pending_btn.clicked.connect(window.apply_pending_actions)
    edit_bar.addWidget(window.apply_pending_btn)

    preview_btn = QPushButton("预览修改")
    preview_btn.setObjectName("previewPendingBtn")
    preview_btn.clicked.connect(window.preview_pending_actions)
    edit_bar.addWidget(preview_btn)

    window.pending_count_label = QLabel("待处理: 0")
    window.pending_count_label.setObjectName("pendingCountLabel")
    edit_bar.addWidget(window.pending_count_label)
    edit_bar.addStretch()

    reject_btn = QPushButton("拒绝")
    reject_btn.setObjectName("rejectActionsBtn")
    reject_btn.clicked.connect(window.reject_all_actions)
    edit_bar.addWidget(reject_btn)
    layout.addLayout(edit_bar)
    return panel


def create_right_panel(window):
    panel = QWidget()
    panel.setObjectName("rightPanel")
    panel.setMaximumWidth(440)
    panel.setMinimumWidth(280)
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(10, 10, 10, 10)
    layout.setSpacing(10)

    header_layout = QHBoxLayout()
    agent_title = QLabel("文策对话")
    agent_title.setObjectName("agentTitleLabel")
    agent_title.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
    header_layout.addWidget(agent_title)
    header_layout.addStretch()

    export_btn = QPushButton("导出")
    export_btn.setObjectName("exportBtn")
    export_btn.setFixedSize(50, 26)
    export_btn.setToolTip("导出对话记录")
    header_layout.addWidget(export_btn)

    file_btn = QPushButton("本地文件")
    file_btn.setObjectName("localFileBtn")
    file_btn.setFixedSize(70, 26)
    file_btn.setToolTip("从电脑选择一个本地文件，读取并插入到当前对话中")
    file_btn.clicked.connect(window.select_local_file)
    header_layout.addWidget(file_btn)

    clear_btn = QPushButton("清空")
    clear_btn.setObjectName("chatClearBtn")
    clear_btn.setFixedSize(40, 26)
    clear_btn.setToolTip("清空当前对话")
    clear_btn.clicked.connect(window.clear_chat)
    header_layout.addWidget(clear_btn)
    layout.addLayout(header_layout)

    control_layout = QFormLayout()
    control_layout.setContentsMargins(0, 0, 0, 0)
    control_layout.setSpacing(8)

    window.mode_combo = QComboBox()
    window.mode_combo.setObjectName("modeCombo")
    window.mode_combo.setEditable(False)
    window.mode_combo.addItems(["文档写作", "问题咨询", "创意写作", "学习辅助"])
    window.mode_combo.setCurrentText(window.chat_mode)
    window.mode_combo.currentTextChanged.connect(window.on_mode_changed)
    window.mode_combo.setMinimumWidth(180)
    control_layout.addRow(QLabel("模式:"), window.mode_combo)

    window.model_combo = QComboBox()
    window.model_combo.setObjectName("modelCombo")
    window.model_combo.setEditable(True)
    model_items = []
    for m in [window.model] + AVAILABLE_MODELS:
        if m and m not in model_items:
            model_items.append(m)
    window.model_combo.addItems(model_items)
    if window.model and window.model in model_items:
        window.model_combo.setCurrentText(window.model)
    else:
        window.model_combo.setCurrentIndex(0)
    window.model_combo.currentTextChanged.connect(window.on_model_changed)
    window.model_combo.setMinimumWidth(240)
    control_layout.addRow(QLabel("模型:"), window.model_combo)

    available_models_label = QLabel("可用模型: " + ", ".join(AVAILABLE_MODELS))
    available_models_label.setObjectName("availableModelsLabel")
    available_models_label.setWordWrap(True)
    available_models_label.setStyleSheet("color:#64748b;font-size:11px;")
    layout.addWidget(available_models_label)

    window.engine_combo = QComboBox()
    window.engine_combo.setObjectName("engineCombo")
    window.engine_combo.setEditable(False)
    window.engine_combo.addItems(["OpenAI API", "本地模型"])
    window.engine_combo.setCurrentText("本地模型" if window.use_local_model else "OpenAI API")
    window.engine_combo.currentTextChanged.connect(window.on_engine_changed)
    window.engine_combo.setMinimumWidth(140)
    control_layout.addRow(QLabel("调用:"), window.engine_combo)

    layout.addLayout(control_layout)

    export_menu = QMenu(window)
    txt_act = QAction("导出为 TXT", window)
    txt_act.triggered.connect(window.export_chat_txt)
    html_act = QAction("导出为 HTML", window)
    html_act.triggered.connect(window.export_chat_html)
    pdf_act = QAction("导出文档为 PDF", window)
    pdf_act.triggered.connect(window.export_document_pdf)
    export_menu.addAction(txt_act)
    export_menu.addAction(html_act)
    export_menu.addAction(pdf_act)
    export_btn.setMenu(export_menu)

    window.chat_display = QTextBrowser()
    window.chat_display.setObjectName("chatDisplay")
    window.chat_display.setOpenExternalLinks(False)
    layout.addWidget(window.chat_display, stretch=1)

    quick_layout = QHBoxLayout()
    quick_label = QLabel("快捷:")
    quick_label.setObjectName("quickLabel")
    quick_layout.addWidget(quick_label)
    for index, (text, cmd) in enumerate([("润色全文", "请对全文进行润色优化"), ("修正语法", "请检查并修正全文语法错误"),
                      ("优化结构", "请分析并优化文档结构"), ("生成摘要", "请为文档生成摘要"),
                      ("提取关键数据", "请提取文档中的关键数据，并以JSON格式输出，标注每条数据所在段落。")], start=1):
        btn = QPushButton(text)
        btn.setObjectName(f"quickCommandBtn{index}")
        btn.clicked.connect(lambda checked, c=cmd: window.send_quick_command(c))
        quick_layout.addWidget(btn)
    layout.addLayout(quick_layout)

    input_layout = QHBoxLayout()
    window.chat_input = QTextEdit()
    window.chat_input.setObjectName("chatInput")
    window.chat_input.setPlaceholderText("输入编辑指令或问题...")
    window.chat_input.setMaximumHeight(90)
    window.chat_input.installEventFilter(window)
    input_layout.addWidget(window.chat_input, stretch=1)

    window.send_btn = QPushButton("发送")
    window.send_btn.setObjectName("sendBtn")
    window.send_btn.setFixedSize(60, 50)
    window.send_btn.clicked.connect(window.send_message)
    input_layout.addWidget(window.send_btn)

    window.cancel_btn = QPushButton("取消请求")
    window.cancel_btn.setObjectName("cancelRequestBtn")
    window.cancel_btn.setFixedSize(90, 50)
    window.cancel_btn.clicked.connect(window.cancel_request)
    window.cancel_btn.setEnabled(False)
    input_layout.addWidget(window.cancel_btn)
    layout.addLayout(input_layout)

    return panel
