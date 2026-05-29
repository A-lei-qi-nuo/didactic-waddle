"""
商用级深色主题定义
"""
from tkinter import ttk


class Theme:
    """
    颜色系统 + ttk 样式注入
    """

    # ── 背景层次 ──
    BG_ROOT    = "#0f1117"
    BG_SIDEBAR = "#1a1d27"
    BG_CARD    = "#22263a"
    BG_CARD_HOVER = "#2a2f47"
    BG_INPUT   = "#181c2a"
    BG_PROMPT  = "#1c2235"
    BG_RESPONSE= "#192330"

    # ── 强调色 ──
    ACCENT_PRIMARY   = "#4f8ef7"
    ACCENT_SECONDARY = "#38bdf8"
    ACCENT_SUCCESS   = "#34d399"
    ACCENT_WARNING   = "#fbbf24"
    ACCENT_DANGER    = "#f87171"

    # ── 文字 ──
    TEXT_PRIMARY   = "#e2e8f0"
    TEXT_SECONDARY = "#94a3b8"
    TEXT_MUTED     = "#4a5568"
    TEXT_INVERSE   = "#0f1117"

    # ── 边框 ──
    BORDER       = "#2d3748"
    BORDER_FOCUS = "#4f8ef7"
    SEPARATOR    = "#1e2433"

    # ── 状态色（流程图用）──
    STATUS_PENDING   = "#4a5568"
    STATUS_RUNNING   = "#fbbf24"
    STATUS_DONE      = "#34d399"
    STATUS_FAILED    = "#f87171"
    STATUS_CANCELLED= "#94a3b8"

    @classmethod
    def apply(cls, style: ttk.Style) -> None:
        """将整套主题应用到 ttk.Style"""
        # 全局
        style.configure(".", background=cls.BG_ROOT)
        style.configure("TFrame", background=cls.BG_ROOT)
        style.configure("Card.TFrame", background=cls.BG_CARD)

        # 标签
        style.configure("TLabel",
            background=cls.BG_ROOT, foreground=cls.TEXT_PRIMARY,
            font=("微软雅黑", 10))
        style.configure("Title.TLabel",
            background=cls.BG_ROOT, foreground=cls.TEXT_PRIMARY,
            font=("微软雅黑", 14, "bold"))
        style.configure("Subtitle.TLabel",
            background=cls.BG_ROOT, foreground=cls.TEXT_SECONDARY,
            font=("微软雅黑", 9))
        style.configure("Heading.TLabel",
            background=cls.BG_ROOT, foreground=cls.ACCENT_PRIMARY,
            font=("微软雅黑", 11, "bold"))
        style.configure("Muted.TLabel",
            background=cls.BG_ROOT, foreground=cls.TEXT_MUTED,
            font=("微软雅黑", 8))

        # 主按钮
        style.configure("Primary.TButton",
            background=cls.ACCENT_PRIMARY, foreground=cls.TEXT_INVERSE,
            font=("微软雅黑", 10, "bold"), borderwidth=0, padding=(16, 8))
        style.map("Primary.TButton",
            background=[("active", "#6ba0f8"), ("disabled", "#3d5a8a")])

        # 次按钮
        style.configure("Secondary.TButton",
            background=cls.BG_CARD, foreground=cls.TEXT_PRIMARY,
            font=("微软雅黑", 10), bordercolor=cls.BORDER,
            borderwidth=1, padding=(12, 6))
        style.map("Secondary.TButton",
            background=[("active", cls.BG_CARD_HOVER), ("disabled", cls.BG_CARD)],
            foreground=[("disabled", cls.TEXT_MUTED)])

        # 危险按钮
        style.configure("Danger.TButton",
            background=cls.ACCENT_DANGER, foreground=cls.TEXT_INVERSE,
            font=("微软雅黑", 10, "bold"), borderwidth=0, padding=(12, 6))
        style.map("Danger.TButton",
            background=[("active", "#fc8a8a"), ("disabled", "#7a3a3a")])

        # 图标按钮
        style.configure("Icon.TButton",
            background="transparent", foreground=cls.TEXT_SECONDARY,
            borderwidth=0, padding=(4, 4))
        style.map("Icon.TButton",
            foreground=[("active", cls.ACCENT_PRIMARY)])

        # 笔记本
        style.configure("TNotebook",
            background=cls.BG_SIDEBAR, borderwidth=0)
        style.configure("TNotebook.Tab",
            background=cls.BG_SIDEBAR, foreground=cls.TEXT_SECONDARY,
            font=("微软雅黑", 10), padding=(12, 6), borderwidth=0)
        style.map("TNotebook.Tab",
            background=[("selected", cls.BG_CARD), ("active", cls.BG_CARD_HOVER)],
            foreground=[("selected", cls.TEXT_PRIMARY), ("active", cls.TEXT_PRIMARY)])

        # 进度条
        style.configure("Horizontal.TProgressbar",
            background=cls.ACCENT_PRIMARY,
            troughcolor=cls.SEPARATOR, borderwidth=0, thickness=6)

        # 输入框
        style.configure("TEntry",
            fieldbackground=cls.BG_INPUT,
            foreground=cls.TEXT_PRIMARY,
            bordercolor=cls.BORDER, borderwidth=1,
            insertcolor=cls.ACCENT_PRIMARY)
        style.map("TEntry",
            fieldbackground=[("focus", cls.BG_CARD)],
            bordercolor=[("focus", cls.BORDER_FOCUS)])
