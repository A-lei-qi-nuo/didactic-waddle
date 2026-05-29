import os
from PyQt6.QtWidgets import QToolBar, QWidget, QLabel, QPushButton, QMenu, QSizePolicy, QStyle
from PyQt6.QtGui import QAction, QFont
from PyQt6.QtCore import QSize

from utils import MEMORY_DIR


def create_toolbar(window):
    toolbar = QToolBar()
    toolbar.setObjectName("topToolbar")
    toolbar.setMovable(False)
    toolbar.setStyleSheet("""
        QToolBar{background:rgba(255,255,255,0.96);border:none;border-bottom:1px solid rgba(37,99,235,0.12);padding:12px 16px;spacing:10px;}
        QToolButton, QPushButton{background:#ffffff;color:#0f172a;border:1px solid #dbeafe;border-radius:10px;padding:8px 12px;}
        QToolButton:hover, QPushButton:hover{background:#eff6ff;border-color:#93c5fd;}
        QToolButton:disabled, QPushButton:disabled{background:#e2e8f0;color:#94a3b8;}
    """)
    toolbar.setIconSize(QSize(18, 18))

    title_label = QLabel("文策 · DocEdit Agent")
    title_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
    title_label.setStyleSheet("color:#0f172a;padding:2px 6px;")
    toolbar.addWidget(title_label)

    upload_act = QAction(window.style().standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton), "上传", window)
    upload_act.triggered.connect(window.upload_docx)
    upload_act.setToolTip("上传DOCX文档 (Ctrl+O)")
    toolbar.addAction(upload_act)

    manage_act = QAction(window.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView), "管理", window)
    manage_act.triggered.connect(window.open_knowledge_manager)
    manage_act.setToolTip("管理已导入的知识库")
    toolbar.addAction(manage_act)

    import_act = QAction(window.style().standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon), "导入知识库", window)
    import_act.triggered.connect(window.import_knowledge_base)
    import_act.setToolTip("导入知识库文档 (PPTX/DOCX/TXT)")
    toolbar.addAction(import_act)

    new_chat_act = QAction(window.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogNewFolder), "新对话", window)
    new_chat_act.triggered.connect(window.new_chat_session)
    new_chat_act.setToolTip("新建对话 (Ctrl+N)")
    toolbar.addAction(new_chat_act)

    settings_act = QAction(window.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView), "设置", window)
    settings_act.triggered.connect(window.open_settings)
    settings_act.setToolTip("API与模型设置")
    toolbar.addAction(settings_act)

    more_btn = QPushButton("更多")
    more_menu = QMenu(window)
    more_menu.setStyleSheet("QMenu{background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;}")
    menu_actions = [
        ("保存", window.save_document),
        ("另存", window.save_document_as),
        ("历史", window.show_history),
        ("查找", window.open_find_bar),
        ("统计", window.show_doc_stats),
        ("撤销", window.undo_last_edit),
        ("重置", window.reset_document),
        ("快照", window.save_version_snapshot),
    ]
    for name, callback in menu_actions:
        action = QAction(name, window)
        action.triggered.connect(callback)
        more_menu.addAction(action)
    more_btn.setMenu(more_menu)
    more_btn.setStyleSheet("QPushButton{background:#f8fafc;color:#0f172a;border:none;border-radius:10px;padding:6px 12px;}QPushButton:hover{background:#eef2ff;}")
    toolbar.addWidget(more_btn)

    spacer = QWidget()
    spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    toolbar.addWidget(spacer)

    window.doc_name_label = QLabel("未加载文档")
    window.doc_name_label.setStyleSheet("color:#64748b;font-size:11px;padding:2px 6px;")
    toolbar.addWidget(window.doc_name_label)

    window.model_label = QLabel(f"模型: {window.model}")
    window.model_label.setStyleSheet("color:#475569;font-size:11px;padding:2px 6px;")
    toolbar.addWidget(window.model_label)

    window.knowledge_label = QLabel(f"知识库: {len(window.knowledge_base)}")
    window.knowledge_label.setStyleSheet("color:#475569;font-size:11px;padding:2px 6px;")
    toolbar.addWidget(window.knowledge_label)

    window.memory_label = QLabel(f"记忆: {len(os.listdir(MEMORY_DIR))}")
    window.memory_label.setStyleSheet("color:#475569;font-size:11px;padding:2px 6px;")
    toolbar.addWidget(window.memory_label)

    window.incognito_action = QAction(window.style().standardIcon(QStyle.StandardPixmap.SP_BrowserStop), "无痕对话", window)
    window.incognito_action.setCheckable(True)
    window.incognito_action.triggered.connect(window.toggle_incognito_mode)
    window.incognito_action.setToolTip("开启后本次对话不保存到历史")
    toolbar.addAction(window.incognito_action)

    return toolbar
