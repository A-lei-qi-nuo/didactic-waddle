"""
UI 页面级组件：侧边栏、底部栏等
"""
import tkinter as tk
from tkinter import ttk

from .theme import Theme


class Sidebar(ttk.Frame):
    """左侧边栏"""

    def __init__(self, parent: ttk.Frame, app_ref, **kwargs):
        super().__init__(parent, **kwargs)
        self.app = app_ref
        self.configure(style="TFrame")
        self._build()

    def _build(self) -> None:
        # Logo
        logo = tk.Frame(self, bg=Theme.BG_SIDEBAR, height=64)
        logo.pack(fill="x", padx=16, pady=(16, 12))
        logo.pack_propagate(False)
        tk.Label(logo, text="⚡", bg=Theme.BG_SIDEBAR,
            fg=Theme.ACCENT_PRIMARY, font=("微软雅黑", 22)).pack(side="left", padx=(0, 8))
        title_frame = tk.Frame(logo, bg=Theme.BG_SIDEBAR)
        title_frame.pack(side="left")
        tk.Label(title_frame, text="编程检测流", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_PRIMARY, font=("微软雅黑", 13, "bold")).pack(anchor="w")
        tk.Label(title_frame, text="AI 多角色协作引擎", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_MUTED, font=("微软雅黑", 8)).pack(anchor="w", pady=(18, 0))

        # 流程图
        tk.Label(self, text="协作流程", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_SECONDARY, font=("微软雅黑", 9, "bold"),
            anchor="w", padx=16).pack(fill="x", pady=(8, 4))
        self.flow_canvas = tk.Canvas(self, height=90, bg=Theme.BG_SIDEBAR,
            highlightthickness=0, bd=0)
        self.flow_canvas.pack(fill="x", padx=8)

        self._separator(padx=12, pady=(8, 8))

        # 角色列表
        tk.Label(self, text="角色窗口", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_SECONDARY, font=("微软雅黑", 9, "bold"),
            anchor="w", padx=16).pack(fill="x", pady=(0, 4))
        self._role_buttons: dict = {}
        roles_container = tk.Frame(self, bg=Theme.BG_SIDEBAR)
        roles_container.pack(fill="x", padx=8, pady=(0, 4))
        for role in self.app.orchestrator.get_ordered_roles():
            btn = tk.Button(
                roles_container, text=role.title, bg=Theme.BG_CARD,
                fg=Theme.TEXT_SECONDARY, font=("微软雅黑", 10),
                activebackground=Theme.BG_CARD_HOVER,
                activeforeground=Theme.TEXT_PRIMARY,
                relief="flat", anchor="w", padx=12, pady=8,
                cursor="hand2",
                command=lambda t=role.title: self.app._select_role(t),
            )
            btn.pack(fill="x", pady=2)
            self._role_buttons[role.title] = btn

        self._separator(padx=12, pady=(8, 8))

        # 工具标签页
        self.tools_notebook = ttk.Notebook(self)
        self.tools_notebook.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self._build_material_tab()
        self._build_workspace_tab()
        self._build_knowledge_tab()
        self._build_settings_tab()

        self.app._update_role_button_highlight()

    def _separator(self, padx=12, pady=(0, 0)) -> None:
        sep = tk.Frame(self, bg=Theme.SEPARATOR, height=1)
        sep.pack(fill="x", padx=padx, pady=pady)

    def _build_material_tab(self) -> None:
        frame = tk.Frame(self.tools_notebook, bg=Theme.BG_SIDEBAR)
        self.tools_notebook.add(frame, text="📁 素材库")
        tk.Label(frame, text="已导入文件", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_SECONDARY, font=("微软雅黑", 9, "bold"),
            anchor="w", padx=8, pady=(8, 4)).pack(fill="x")
        self.material_list = tk.Text(frame, bg=Theme.BG_INPUT, fg=Theme.TEXT_PRIMARY,
            font=("Consolas", 9), relief="flat", bd=0, highlightthickness=0,
            state="disabled", padx=8, pady=6)
        self.material_list.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        btn_row = tk.Frame(frame, bg=Theme.BG_SIDEBAR)
        btn_row.pack(fill="x", padx=8, pady=(0, 8))
        for label, cmd in [("导入文件", self.app.import_files),
                            ("导入文件夹", self.app.import_folder)]:
            b = tk.Button(btn_row, text=label, bg=Theme.BG_CARD, fg=Theme.TEXT_PRIMARY,
                font=("微软雅黑", 9), activebackground=Theme.BG_CARD_HOVER,
                relief="flat", padx=8, pady=5, cursor="hand2", command=cmd)
            b.pack(side="left", fill="x", expand=True, padx=(0, 4) if label == "导入文件" else (0, 0))

    def _build_workspace_tab(self) -> None:
        frame = tk.Frame(self.tools_notebook, bg=Theme.BG_SIDEBAR)
        self.tools_notebook.add(frame, text="💼 工作区")
        tk.Label(frame, text="工作区根目录", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_SECONDARY, font=("微软雅黑", 9, "bold"),
            anchor="w", padx=8, pady=(8, 4)).pack(fill="x")
        self.ws_path_var = tk.StringVar(value="未选择工作区")
        tk.Label(frame, textvariable=self.ws_path_var, bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_MUTED, font=("微软雅黑", 8),
            anchor="w", wraplength=210, padx=8).pack(fill="x")
        tk.Button(frame, text="选择工作区", bg=Theme.BG_CARD, fg=Theme.TEXT_PRIMARY,
            font=("微软雅黑", 9), activebackground=Theme.BG_CARD_HOVER,
            relief="flat", padx=8, pady=5, cursor="hand2",
            command=self.app.select_workspace).pack(fill="x", padx=8, pady=(4, 4))
        self.ws_list = tk.Listbox(frame, bg=Theme.BG_INPUT, fg=Theme.TEXT_PRIMARY,
            font=("Consolas", 9), relief="flat", bd=0,
            highlightbackground=Theme.BORDER, highlightcolor=Theme.BORDER,
            selectbackground=Theme.ACCENT_PRIMARY,
            selectforeground=Theme.TEXT_INVERSE, activestyle="none")
        self.ws_list.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        self.ws_list.bind("<<ListboxSelect>>", lambda e: None)
        self.ws_list.bind("<Double-Button-1>",
            lambda _: self.app.open_selected_workspace_file())
        btn_row = tk.Frame(frame, bg=Theme.BG_SIDEBAR)
        btn_row.pack(fill="x", padx=8, pady=(0, 8))
        for label, cmd in [("打开文件", self.app.open_selected_workspace_file),
                            ("刷新", self.app.refresh_workspace_files)]:
            b = tk.Button(btn_row, text=label, bg=Theme.BG_CARD, fg=Theme.TEXT_PRIMARY,
                font=("微软雅黑", 9), activebackground=Theme.BG_CARD_HOVER,
                relief="flat", padx=8, pady=5, cursor="hand2", command=cmd)
            b.pack(side="left", fill="x", expand=True, padx=(0, 4) if label == "打开文件" else (0, 0))

    def _build_knowledge_tab(self) -> None:
        frame = tk.Frame(self.tools_notebook, bg=Theme.BG_SIDEBAR)
        self.tools_notebook.add(frame, text="🧠 知识库")
        tk.Label(frame, text="已学习知识", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_SECONDARY, font=("微软雅黑", 9, "bold"),
            anchor="w", padx=8, pady=(8, 4)).pack(fill="x")
        self.kb_list = tk.Text(frame, bg=Theme.BG_INPUT, fg=Theme.TEXT_PRIMARY,
            font=("微软雅黑", 9), relief="flat", bd=0, highlightthickness=0,
            state="disabled", padx=8, pady=6)
        self.kb_list.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        btn_row = tk.Frame(frame, bg=Theme.BG_SIDEBAR)
        btn_row.pack(fill="x", padx=8, pady=(0, 8))
        tk.Button(btn_row, text="学习导入文件", bg=Theme.ACCENT_PRIMARY,
            fg=Theme.TEXT_INVERSE, font=("微软雅黑", 9, "bold"),
            activebackground="#6ba0f8", relief="flat", padx=8, pady=5,
            cursor="hand2", command=self.app.learn_imported_files).pack(
                side="left", fill="x", expand=True, padx=(0, 4))
        tk.Button(btn_row, text="清空知识库", bg=Theme.BG_CARD,
            fg=Theme.ACCENT_DANGER, font=("微软雅黑", 9),
            activebackground=Theme.BG_CARD_HOVER, relief="flat",
            padx=8, pady=5, cursor="hand2",
            command=self.app._clear_knowledge_base).pack(side="left", fill="x", expand=True)

    def _build_settings_tab(self) -> None:
        frame = tk.Frame(self.tools_notebook, bg=Theme.BG_SIDEBAR)
        self.tools_notebook.add(frame, text="⚙ 设置")
        tk.Label(frame, text="API 配置", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_SECONDARY, font=("微软雅黑", 9, "bold"),
            anchor="w", padx=12, pady=(12, 8)).pack(fill="x")
        cfg = tk.Frame(frame, bg=Theme.BG_SIDEBAR)
        cfg.pack(fill="x", padx=8)

        for label, default in [("API Key", ""), ("模型", "qwen3.5-omni-plus-2026-03-15"),
                                ("API 地址", "https://api.openai.com/v1/chat/completions")]:
            tk.Label(cfg, text=label, bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_SECONDARY,
                font=("微软雅黑", 9), anchor="w").pack(fill="x", pady=(0, 2))
            ent = ttk.Entry(cfg, width=40)
            ent.insert(0, default)
            ent.pack(fill="x", pady=(0, 8))
            if label == "API Key":
                self.api_key_entry = ent
            elif label == "模型":
                self.model_entry = ent
            else:
                self.api_url_entry = ent

        tk.Button(cfg, text="💾 保存配置", bg=Theme.ACCENT_PRIMARY,
            fg=Theme.TEXT_INVERSE, font=("微软雅黑", 9, "bold"),
            activebackground="#6ba0f8", relief="flat", padx=8, pady=6,
            cursor="hand2", command=self.app._save_settings).pack(fill="x", pady=(0, 6))
        tk.Button(cfg, text="🗑 清空所有结果", bg=Theme.BG_CARD,
            fg=Theme.ACCENT_DANGER, font=("微软雅黑", 9),
            activebackground=Theme.BG_CARD_HOVER, relief="flat",
            padx=8, pady=6, cursor="hand2",
            command=self.app._confirm_clear_all).pack(fill="x")


class Footer(ttk.Frame):
    """底部操作栏"""

    def __init__(self, parent: tk.Misc, app_ref, **kwargs):
        super().__init__(parent, **kwargs)
        self.app = app_ref
        self.configure(style="TFrame")
        self._build()

    def _build(self) -> None:
        inner = tk.Frame(self, bg=Theme.BG_SIDEBAR)
        inner.pack(fill="both", expand=True, padx=16, pady=10)

        # Prompt 输入
        tk.Label(inner, text="需求描述", bg=Theme.BG_SIDEBAR,
            fg=Theme.TEXT_SECONDARY, font=("微软雅黑", 9, "bold"),
            anchor="w").pack(anchor="w", pady=(0, 4))
        input_frame = tk.Frame(inner, bg=Theme.BG_INPUT, relief="flat", bd=0)
        input_frame.pack(fill="x", pady=(0, 8))
        self.requirement_entry = tk.Text(
            input_frame, bg=Theme.BG_INPUT, fg=Theme.TEXT_PRIMARY,
            font=("微软雅黑", 10), relief="flat", bd=0,
            highlightthickness=0, insertbackground=Theme.ACCENT_PRIMARY,
            wrap="word", padx=12, pady=8, height=4,
        )
        self.requirement_entry.pack(side="left", fill="both", expand=True)
        self.requirement_entry.bind("<Return>",
            lambda e: (self.app.start_flow() or "break"))
        self.requirement_entry.bind("<Shift-Return>",
            lambda e: self.requirement_entry.insert("insert", "\n") or "break")

        # 按钮行
        btn_frame = tk.Frame(inner, bg=Theme.BG_SIDEBAR)
        btn_frame.pack(fill="x")

        left = tk.Frame(btn_frame, bg=Theme.BG_SIDEBAR)
        left.pack(side="left")
        self.import_file_btn = tk.Button(left, text="📂 导入文件",
            bg=Theme.BG_CARD, fg=Theme.TEXT_PRIMARY, font=("微软雅黑", 10),
            activebackground=Theme.BG_CARD_HOVER, relief="flat",
            padx=14, pady=6, cursor="hand2", command=self.app.import_files)
        self.import_file_btn.pack(side="left", padx=(0, 8))
        self.import_folder_btn = tk.Button(left, text="📁 导入文件夹",
            bg=Theme.BG_CARD, fg=Theme.TEXT_PRIMARY, font=("微软雅黑", 10),
            activebackground=Theme.BG_CARD_HOVER, relief="flat",
            padx=14, pady=6, cursor="hand2", command=self.app.import_folder)
        self.import_folder_btn.pack(side="left", padx=(0, 8))
        self.export_btn = tk.Button(left, text="📄 导出报告",
            bg=Theme.BG_CARD, fg=Theme.TEXT_PRIMARY, font=("微软雅黑", 10),
            activebackground=Theme.BG_CARD_HOVER, relief="flat",
            padx=14, pady=6, cursor="hand2", command=self.app.export_report)
        self.export_btn.pack(side="left")

        right = tk.Frame(btn_frame, bg=Theme.BG_SIDEBAR)
        right.pack(side="right")
        self.cancel_btn = tk.Button(right, text="⏹ 取消",
            bg=Theme.ACCENT_DANGER, fg=Theme.TEXT_INVERSE,
            font=("微软雅黑", 10, "bold"), activebackground="#fc8a8a",
            relief="flat", padx=18, pady=6, cursor="hand2",
            state="disabled", command=self.app.cancel_flow)
        self.cancel_btn.pack(side="left", padx=(0, 8))
        self.run_btn = tk.Button(right, text="▶ 开始流程",
            bg=Theme.ACCENT_PRIMARY, fg=Theme.TEXT_INVERSE,
            font=("微软雅黑", 10, "bold"), activebackground="#6ba0f8",
            relief="flat", padx=22, pady=6, cursor="hand2",
            command=self.app.start_flow)
        self.run_btn.pack(side="left")

        # 进度条
        self.progress_var = tk.DoubleVar(value=0.0)
        pb_frame = tk.Frame(self, bg=Theme.BG_SIDEBAR, height=12)
        pb_frame.pack(fill="x", padx=0, pady=(6, 0))
        pb_frame.pack_propagate(False)
        self.progress_bar = ttk.Progressbar(
            pb_frame, variable=self.progress_var, style="Horizontal.TProgressbar")
        self.progress_bar.pack(fill="x", padx=0, ipady=3)
