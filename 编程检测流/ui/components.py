"""
UI 通用组件
"""
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

from .theme import Theme


class StatusBadge(ttk.Label):
    """状态徽章"""

    _MAP = {
        "pending":   ("#4a5568", "#e2e8f0", "⏳ 等待"),
        "running":   ("#fbbf24", "#0f1117", "⚡ 运行中"),
        "done":      ("#34d399", "#0f1117", "✅ 完成"),
        "failed":    ("#f87171", "#0f1117", "❌ 失败"),
        "cancelled": ("#94a3b8", "#0f1117", "⛔ 已取消"),
    }

    def __init__(self, parent: tk.Misc, status: str = "pending"):
        bg, fg, text = self._MAP.get(status, self._MAP["pending"])
        super().__init__(
            parent, text=text, background=bg, foreground=fg,
            font=("微软雅黑", 9, "bold"), padding=(8, 3),
            anchor="center",
        )

    def set(self, status: str) -> None:
        bg, fg, text = self._MAP.get(status, self._MAP["pending"])
        self.configure(background=bg, foreground=fg, text=text)


class ModernCard(ttk.Frame):
    """现代扁平卡片容器"""

    def __init__(self, parent: tk.Misc, **kwargs):
        super().__init__(parent, style="Card.TFrame", **kwargs)


class ScrollableFrame(ttk.Frame):
    """自带滚动的 Frame（垂直方向）"""

    def __init__(self, parent: tk.Misc, **kwargs):
        super().__init__(parent, **kwargs)

        self._v_scroll = ttk.Scrollbar(self, orient="vertical")
        self._v_scroll.pack(side="right", fill="y")

        self._canvas = tk.Canvas(
            self, bg=Theme.BG_ROOT,
            highlightthickness=0, bd=0,
            yscrollcommand=self._v_scroll.set,
        )
        self._canvas.pack(side="left", fill="both", expand=True)
        self._v_scroll.configure(command=self._canvas.yview)

        self._inner = ttk.Frame(self._canvas)
        self._canvas.create_window((0, 0), window=self._inner, anchor="nw")

        self._inner.bind("<Configure>",
            lambda _: self._canvas.configure(scrollregion=self._canvas.bbox("all")))

    def inner(self) -> ttk.Frame:
        """返回内部 Frame（往里放组件）"""
        return self._inner


class ClickableLabel(tk.Label):
    """支持点击事件的 Label"""

    def __init__(self, parent: tk.Misc, command: callable = None, **kwargs):
        super().__init__(parent, **kwargs)
        self._command = command
        if command:
            self.configure(cursor="hand2")
            self.bind("<Button-1>", lambda _: command())
