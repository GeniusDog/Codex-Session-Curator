"""Codex Session Curator / Codex 会话标题编辑器

Developer: 烛龙
Homepage: https://github.com/GeniusDog
"""

import json
import os
import shutil
import tempfile
import webbrowser
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk


INDEX_PATH = Path.home() / ".codex" / "session_index.jsonl"
SESSIONS_DIR = Path.home() / ".codex" / "sessions"
BACKUP_DIR = Path.home() / ".codex" / "session_index_backups"
PREVIEW_MESSAGE_LIMIT = 80
AUTHOR_NAME = "烛龙"
AUTHOR_URL = "https://github.com/GeniusDog"

BG_APP = "#f4efe7"
BG_PANEL = "#fbf7f2"
BG_CARD = "#fffdf9"
BG_HERO = "#17313e"
FG_HERO = "#f8f1e7"
FG_MUTED = "#5f6c74"
ACCENT = "#c86d3c"
ACCENT_DARK = "#a95428"
ACCENT_SOFT = "#efe0d4"
DANGER = "#a63f36"
BORDER = "#d8c8b8"
TREE_BG = "#fffaf5"
TREE_ALT = "#f7efe6"
TREE_SELECT = "#df7f4f"
SUCCESS = "#2d6a4f"


@dataclass
class SessionItem:
    session_id: str
    title: str
    updated_at: str
    indexed: bool
    session_file: Path | None


def iso_now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def parse_session_id_from_path(path: Path) -> str:
    name = path.stem
    parts = name.split("-")
    if len(parts) >= 5:
        return "-".join(parts[-5:])
    return name


def discover_session_files() -> dict[str, Path]:
    result: dict[str, Path] = {}
    if not SESSIONS_DIR.exists():
        return result
    for file_path in SESSIONS_DIR.rglob("*.jsonl"):
        result[parse_session_id_from_path(file_path)] = file_path
    return result


def maybe_fix_mojibake(text: str) -> str:
    if not text:
        return text
    try:
        fixed = text.encode("gbk").decode("utf-8")
        if fixed:
            return fixed
    except Exception:
        pass
    return text


def normalize_text(value: str) -> str:
    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    return maybe_fix_mojibake(text)


def format_timestamp(value: str) -> str:
    if not value:
        return "-"
    candidates = [value]
    if value.endswith("Z"):
        candidates.append(value[:-1] + "+00:00")
    for candidate in candidates:
        try:
            dt = datetime.fromisoformat(candidate)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return value


def load_index_rows() -> list[dict]:
    rows: list[dict] = []
    if not INDEX_PATH.exists():
        return rows
    with INDEX_PATH.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def load_sessions() -> list[SessionItem]:
    indexed_rows = load_index_rows()
    session_files = discover_session_files()
    sessions: list[SessionItem] = []
    seen_ids: set[str] = set()

    for row in indexed_rows:
        session_id = str(row.get("id", "")).strip()
        if not session_id:
            continue
        sessions.append(
            SessionItem(
                session_id=session_id,
                title=maybe_fix_mojibake(str(row.get("thread_name", ""))),
                updated_at=str(row.get("updated_at", "")),
                indexed=True,
                session_file=session_files.get(session_id),
            )
        )
        seen_ids.add(session_id)

    for session_id, file_path in session_files.items():
        if session_id in seen_ids:
            continue
        updated_at = datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(timespec="seconds")
        sessions.append(
            SessionItem(
                session_id=session_id,
                title="",
                updated_at=updated_at,
                indexed=False,
                session_file=file_path,
            )
        )

    sessions.sort(key=lambda item: item.updated_at or "", reverse=True)
    return sessions


def backup_index_file() -> Path | None:
    if not INDEX_PATH.exists():
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = BACKUP_DIR / f"session_index-{timestamp}.jsonl.bak"
    shutil.copy2(INDEX_PATH, backup_path)
    return backup_path


def save_sessions(items: list[SessionItem]) -> Path | None:
    existing_rows = load_index_rows()
    row_map: dict[str, dict] = {}

    for row in existing_rows:
        session_id = str(row.get("id", "")).strip()
        if session_id:
            row_map[session_id] = row

    for item in items:
        if item.session_id in row_map:
            row_map[item.session_id]["thread_name"] = item.title
            row_map[item.session_id]["updated_at"] = item.updated_at or row_map[item.session_id].get("updated_at") or iso_now()
        elif item.title.strip():
            row_map[item.session_id] = {
                "id": item.session_id,
                "thread_name": item.title,
                "updated_at": item.updated_at or iso_now(),
            }

    all_ids = [item.session_id for item in items if item.session_id in row_map]

    backup_path = backup_index_file()
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="session_index_", suffix=".jsonl", dir=str(INDEX_PATH.parent))
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        with temp_path.open("w", encoding="utf-8", newline="\n") as f:
            for session_id in all_ids:
                f.write(json.dumps(row_map[session_id], ensure_ascii=False) + "\n")
        temp_path.replace(INDEX_PATH)
    finally:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
    return backup_path


def delete_session_files(item: SessionItem) -> None:
    session_file = item.session_file
    if session_file is None or not session_file.exists():
        return

    resolved_file = session_file.resolve()
    resolved_root = SESSIONS_DIR.resolve()
    if resolved_root not in resolved_file.parents:
        raise ValueError(f"会话文件不在预期目录内：{resolved_file}")

    resolved_file.unlink(missing_ok=True)

    current_dir = resolved_file.parent
    while current_dir != resolved_root:
        try:
            current_dir.rmdir()
        except OSError:
            break
        current_dir = current_dir.parent


def extract_text_from_content(content: list[dict]) -> str:
    parts: list[str] = []
    for chunk in content:
        if not isinstance(chunk, dict):
            continue
        chunk_type = chunk.get("type")
        if chunk_type in {"input_text", "output_text"} and chunk.get("text"):
            parts.append(str(chunk["text"]))
    return normalize_text("\n".join(parts))


def parse_message_from_record(record: dict) -> tuple[str, str] | None:
    record_type = record.get("type")

    if record_type == "response_item":
        payload = record.get("payload", {})
        if payload.get("type") == "message":
            role = payload.get("role")
            text = extract_text_from_content(payload.get("content", []))
            if role in {"user", "assistant"} and text:
                return role, text

    if record_type == "event_msg":
        payload = record.get("payload", {})
        event_type = payload.get("type")
        if event_type == "user_message":
            text = normalize_text(str(payload.get("message", "")))
            if text:
                return "user", text
        if event_type == "agent_message":
            text = normalize_text(str(payload.get("message", "")))
            if text:
                return "assistant", text

    role = record.get("role")
    if role in {"user", "assistant"}:
        text = normalize_text(str(record.get("content") or record.get("text") or ""))
        if text:
            return role, text

    return None


def build_session_preview(session_file: Path | None, message_limit: int = PREVIEW_MESSAGE_LIMIT) -> str:
    if session_file is None or not session_file.exists():
        return "没有找到对应的本地 session 文件。"

    lines: list[str] = []
    message_count = 0
    last_signature: tuple[str, str] | None = None

    try:
        with session_file.open("r", encoding="utf-8") as f:
            for raw_line in f:
                raw_line = raw_line.strip()
                if not raw_line:
                    continue
                try:
                    record = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue

                parsed = parse_message_from_record(record)
                if not parsed:
                    continue

                role, text = parsed
                signature = (role, text)
                if signature == last_signature:
                    continue
                last_signature = signature
                prefix = "用户" if role == "user" else "助手"
                lines.append(f"[{prefix}]\n{text}")
                message_count += 1
                if message_count >= message_limit:
                    lines.append("\n... 仅显示前面的部分消息，避免预览过长。")
                    break
    except Exception as exc:
        return f"读取对话内容失败：{exc}"

    if not lines:
        return "这个 session 里暂时没有可提取的用户或助手对话内容。"

    return "\n\n".join(lines)


class SessionTitleEditor:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Codex 会话标题编辑器 | Codex Session Curator | 烛龙")
        self.root.geometry("1440x920")
        self.root.minsize(1160, 760)
        self.root.configure(bg=BG_APP)

        self.sessions: list[SessionItem] = []
        self.selected_session_id: str | None = None

        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value="正在准备界面...")
        self.hero_stats_var = tk.StringVar(value="")
        self.session_id_var = tk.StringVar()
        self.indexed_var = tk.StringVar()
        self.updated_at_var = tk.StringVar()
        self.session_file_var = tk.StringVar()

        self._configure_style()
        self._build_ui()
        self.refresh_sessions()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure(".", background=BG_PANEL, foreground="#1f2a30", font=("Microsoft YaHei UI", 10))
        style.configure("Panel.TFrame", background=BG_PANEL)
        style.configure("Card.TFrame", background=BG_CARD, relief="flat")
        style.configure("Hero.TFrame", background=BG_HERO)
        style.configure("Title.TLabel", background=BG_PANEL, foreground="#203038", font=("Microsoft YaHei UI", 15, "bold"))
        style.configure("Section.TLabel", background=BG_CARD, foreground="#203038", font=("Microsoft YaHei UI", 12, "bold"))
        style.configure("Muted.TLabel", background=BG_CARD, foreground=FG_MUTED, font=("Microsoft YaHei UI", 9))
        style.configure("Value.TLabel", background=BG_CARD, foreground="#23333b", font=("Consolas", 10))
        style.configure("HeroTitle.TLabel", background=BG_HERO, foreground=FG_HERO, font=("Microsoft YaHei UI", 25, "bold"))
        style.configure("HeroSubtitle.TLabel", background=BG_HERO, foreground="#f0cbb5", font=("Georgia", 13, "bold"))
        style.configure("HeroBody.TLabel", background=BG_HERO, foreground="#d9e3e8", font=("Microsoft YaHei UI", 10))
        style.configure("Stat.TLabel", background=BG_HERO, foreground="#f5d6c1", font=("Microsoft YaHei UI", 10, "bold"))

        style.configure(
            "Primary.TButton",
            background=ACCENT,
            foreground="white",
            borderwidth=0,
            focusthickness=0,
            padding=(14, 9),
            font=("Microsoft YaHei UI", 10, "bold"),
        )
        style.map("Primary.TButton", background=[("active", ACCENT_DARK), ("pressed", ACCENT_DARK)])

        style.configure(
            "Secondary.TButton",
            background=ACCENT_SOFT,
            foreground="#40281c",
            borderwidth=0,
            padding=(12, 8),
            font=("Microsoft YaHei UI", 10),
        )
        style.map("Secondary.TButton", background=[("active", "#e4cfbe"), ("pressed", "#dbc2af")])

        style.configure(
            "Danger.TButton",
            background="#efd0cc",
            foreground=DANGER,
            borderwidth=0,
            padding=(12, 8),
            font=("Microsoft YaHei UI", 10, "bold"),
        )
        style.map("Danger.TButton", background=[("active", "#e3bbb6"), ("pressed", "#dba9a2")])

        style.configure(
            "Link.TButton",
            background=BG_HERO,
            foreground="#ffd7bf",
            borderwidth=0,
            padding=(6, 4),
            font=("Microsoft YaHei UI", 10, "underline"),
        )
        style.map("Link.TButton", background=[("active", BG_HERO), ("pressed", BG_HERO)], foreground=[("active", "#fff0e3")])

        style.configure("Search.TEntry", fieldbackground="white", bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, padding=8)
        style.configure("ReadOnly.TEntry", fieldbackground="#fbf3ea", bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, padding=8)

        style.configure(
            "Session.Treeview",
            background=TREE_BG,
            fieldbackground=TREE_BG,
            foreground="#23333b",
            rowheight=32,
            bordercolor=BORDER,
            borderwidth=0,
            font=("Microsoft YaHei UI", 10),
        )
        style.configure(
            "Session.Treeview.Heading",
            background="#efe2d2",
            foreground="#203038",
            relief="flat",
            padding=(10, 10),
            font=("Microsoft YaHei UI", 10, "bold"),
        )
        style.map("Session.Treeview", background=[("selected", TREE_SELECT)], foreground=[("selected", "white")])
        style.map("Session.Treeview.Heading", background=[("active", "#ead9c6")])

        style.configure("Vertical.TScrollbar", background="#d4c1af", troughcolor="#f1e6da", borderwidth=0, arrowsize=13)

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        hero = tk.Frame(self.root, bg=BG_HERO, padx=26, pady=22)
        hero.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 10))
        hero.columnconfigure(0, weight=1)

        ttk.Label(hero, text="Codex 会话标题编辑器", style="HeroTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(hero, text="Codex Session Curator", style="HeroSubtitle.TLabel").grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Label(
            hero,
            text="整理本地 Codex 会话标题、预览对话内容、清理无用记录，让回顾历史更轻松。",
            style="HeroBody.TLabel",
        ).grid(row=2, column=0, sticky="w", pady=(10, 8))
        ttk.Label(
            hero,
            text=f"开发者：{AUTHOR_NAME}    主页：{AUTHOR_URL}",
            style="HeroBody.TLabel",
        ).grid(row=3, column=0, sticky="w", pady=(0, 4))
        ttk.Button(hero, text="打开开发者主页", style="Link.TButton", command=self.open_author_homepage).grid(row=3, column=1, sticky="e")

        stats_row = tk.Frame(hero, bg=BG_HERO)
        stats_row.grid(row=4, column=0, sticky="ew", pady=(4, 0))
        stats_row.columnconfigure(0, weight=1)
        ttk.Label(stats_row, textvariable=self.hero_stats_var, style="Stat.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(stats_row, textvariable=self.status_var, style="HeroBody.TLabel").grid(row=0, column=1, sticky="e")

        content = ttk.Frame(self.root, style="Panel.TFrame", padding=(18, 0, 18, 18))
        content.grid(row=1, column=0, sticky="nsew")
        content.columnconfigure(0, weight=5)
        content.columnconfigure(1, weight=6)
        content.rowconfigure(0, weight=1)

        left = ttk.Frame(content, style="Panel.TFrame")
        right = ttk.Frame(content, style="Panel.TFrame")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        right.grid(row=0, column=1, sticky="nsew")
        left.columnconfigure(0, weight=1)
        left.rowconfigure(2, weight=1)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)

        search_card = tk.Frame(left, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        search_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        search_card.columnconfigure(0, weight=1)
        ttk.Label(search_card, text="会话总览", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(search_card, text="按标题、Session ID 或更新时间搜索。", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 12))
        search_entry = ttk.Entry(search_card, textvariable=self.search_var, style="Search.TEntry", font=("Microsoft YaHei UI", 11))
        search_entry.grid(row=2, column=0, sticky="ew")
        self.search_var.trace_add("write", lambda *_: self.populate_tree())

        tip_card = tk.Frame(left, bg=ACCENT_SOFT, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)
        tip_card.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        tk.Label(
            tip_card,
            text="小建议：先点开右侧对话预览，再统一命名，检索体验会明显更好。",
            bg=ACCENT_SOFT,
            fg="#5b3423",
            font=("Microsoft YaHei UI", 10),
            anchor="w",
            justify="left",
        ).grid(row=0, column=0, sticky="ew")

        list_card = tk.Frame(left, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
        list_card.grid(row=2, column=0, sticky="nsew")
        list_card.columnconfigure(0, weight=1)
        list_card.rowconfigure(0, weight=1)

        columns = ("title", "updated_at", "indexed", "session_id")
        self.tree = ttk.Treeview(list_card, columns=columns, show="headings", selectmode="browse", style="Session.Treeview")
        self.tree.heading("title", text="当前标题")
        self.tree.heading("updated_at", text="更新时间")
        self.tree.heading("indexed", text="状态")
        self.tree.heading("session_id", text="Session ID")
        self.tree.column("title", width=300, anchor="w")
        self.tree.column("updated_at", width=170, anchor="w")
        self.tree.column("indexed", width=90, anchor="center")
        self.tree.column("session_id", width=265, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.tag_configure("odd", background=TREE_ALT)
        self.tree.tag_configure("even", background=TREE_BG)

        tree_scrollbar = ttk.Scrollbar(list_card, orient="vertical", command=self.tree.yview)
        tree_scrollbar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=tree_scrollbar.set)

        info_card = tk.Frame(right, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        info_card.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        info_card.columnconfigure(1, weight=1)

        ttk.Label(info_card, text="会话信息", style="Section.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(info_card, text="当前选中的会话会在这里展示元数据。", style="Muted.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 14))

        self._meta_row(info_card, 2, "Session ID", self.session_id_var)
        self._meta_row(info_card, 3, "状态", self.indexed_var)
        self._meta_row(info_card, 4, "更新时间", self.updated_at_var)
        self._meta_row(info_card, 5, "本地文件", self.session_file_var)

        title_card = tk.Frame(right, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        title_card.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        title_card.columnconfigure(0, weight=1)
        ttk.Label(title_card, text="标题编辑", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(title_card, text="看完预览后在这里改名，保存会同步写回本地索引。", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 12))
        self.title_text = tk.Text(
            title_card,
            height=3,
            wrap="word",
            font=("Microsoft YaHei UI", 12),
            bg="#fffaf5",
            fg="#223238",
            bd=0,
            insertbackground=ACCENT,
            relief="flat",
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
        )
        self.title_text.grid(row=2, column=0, sticky="ew")

        preview_card = tk.Frame(right, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        preview_card.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        preview_card.columnconfigure(0, weight=1)
        preview_card.rowconfigure(2, weight=1)

        preview_top = tk.Frame(preview_card, bg=BG_CARD)
        preview_top.grid(row=0, column=0, sticky="ew")
        preview_top.columnconfigure(0, weight=1)
        ttk.Label(preview_top, text="对话预览", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Button(preview_top, text="刷新预览", style="Secondary.TButton", command=self.refresh_preview).grid(row=0, column=1, sticky="e")
        ttk.Label(preview_card, text="展示本地保存的用户与助手消息，帮助你快速判断命名。", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 12))

        preview_wrap = tk.Frame(preview_card, bg=BG_CARD)
        preview_wrap.grid(row=2, column=0, sticky="nsew")
        preview_wrap.columnconfigure(0, weight=1)
        preview_wrap.rowconfigure(0, weight=1)

        self.preview_text = tk.Text(
            preview_wrap,
            wrap="word",
            font=("Consolas", 10),
            bg="#fbf7f2",
            fg="#24343b",
            bd=0,
            relief="flat",
            padx=14,
            pady=14,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
        )
        self.preview_text.grid(row=0, column=0, sticky="nsew")
        self.preview_text.configure(state="disabled")

        preview_scrollbar = ttk.Scrollbar(preview_wrap, orient="vertical", command=self.preview_text.yview)
        preview_scrollbar.grid(row=0, column=1, sticky="ns")
        self.preview_text.configure(yscrollcommand=preview_scrollbar.set)

        action_card = tk.Frame(right, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=16)
        action_card.grid(row=3, column=0, sticky="ew")
        for idx in range(6):
            action_card.columnconfigure(idx, weight=1)

        ttk.Button(action_card, text="保存修改", style="Primary.TButton", command=self.save_current).grid(row=0, column=0, padx=(0, 8), sticky="ew")
        ttk.Button(action_card, text="刷新列表", style="Secondary.TButton", command=self.refresh_sessions).grid(row=0, column=1, padx=(0, 8), sticky="ew")
        ttk.Button(action_card, text="恢复原值", style="Secondary.TButton", command=self.restore_selected).grid(row=0, column=2, padx=(0, 8), sticky="ew")
        ttk.Button(action_card, text="删除会话", style="Danger.TButton", command=self.delete_current).grid(row=0, column=3, padx=(0, 8), sticky="ew")
        ttk.Button(action_card, text="打开索引目录", style="Secondary.TButton", command=self.open_index_folder).grid(row=0, column=4, padx=(0, 8), sticky="ew")
        ttk.Button(action_card, text="打开会话文件", style="Secondary.TButton", command=self.open_session_file).grid(row=0, column=5, sticky="ew")

        footer_card = tk.Frame(right, bg=BG_PANEL)
        footer_card.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        tk.Label(
            footer_card,
            text=f"Developer: {AUTHOR_NAME}  |  {AUTHOR_URL}",
            bg=BG_PANEL,
            fg=FG_MUTED,
            font=("Microsoft YaHei UI", 9),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")
        link_label = tk.Label(
            footer_card,
            text="访问主页",
            bg=BG_PANEL,
            fg=ACCENT_DARK,
            font=("Microsoft YaHei UI", 9, "underline"),
            cursor="hand2",
        )
        link_label.grid(row=0, column=1, sticky="e", padx=(12, 0))
        link_label.bind("<Button-1>", lambda _event: self.open_author_homepage())

    def _meta_row(self, parent: tk.Widget, row: int, label: str, variable: tk.StringVar) -> None:
        ttk.Label(parent, text=label, style="Muted.TLabel").grid(row=row, column=0, sticky="nw", padx=(0, 10), pady=(0, 10))
        entry = ttk.Entry(parent, textvariable=variable, state="readonly", style="ReadOnly.TEntry")
        entry.grid(row=row, column=1, sticky="ew", pady=(0, 10))

    def refresh_sessions(self) -> None:
        current_id = self.selected_session_id
        self.sessions = load_sessions()
        self.populate_tree()

        indexed_count = sum(1 for item in self.sessions if item.indexed)
        pending_count = len(self.sessions) - indexed_count
        self.hero_stats_var.set(f"总会话 {len(self.sessions)}    已入索引 {indexed_count}    未入索引 {pending_count}")
        self.status_var.set("列表已刷新")

        if self.sessions and current_id is None:
            current_id = self.sessions[0].session_id

        if current_id and self.tree.exists(current_id):
            self.tree.selection_set(current_id)
            self.tree.focus(current_id)
            self.on_select()
        elif self.sessions:
            first_id = self.sessions[0].session_id
            self.tree.selection_set(first_id)
            self.tree.focus(first_id)
            self.on_select()
        else:
            self.clear_editor()

    def populate_tree(self) -> None:
        keyword = self.search_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())

        visible_items = []
        for item in self.sessions:
            haystack = f"{item.title} {item.session_id} {item.updated_at}".lower()
            if keyword and keyword not in haystack:
                continue
            visible_items.append(item)

        for idx, item in enumerate(visible_items):
            status_text = "已入索引" if item.indexed else "未入索引"
            display_title = item.title if item.title.strip() else "(空标题)"
            updated_display = format_timestamp(item.updated_at)
            tag = "even" if idx % 2 == 0 else "odd"
            self.tree.insert("", "end", iid=item.session_id, values=(display_title, updated_display, status_text, item.session_id), tags=(tag,))

        self.status_var.set(f"显示 {len(visible_items)} 条结果")

    def on_select(self, _event=None) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        session_id = selection[0]
        item = self.find_session(session_id)
        if item is None:
            return

        self.selected_session_id = session_id
        self.session_id_var.set(item.session_id)
        self.indexed_var.set("已入索引" if item.indexed else "未入索引")
        self.updated_at_var.set(format_timestamp(item.updated_at))
        self.session_file_var.set(str(item.session_file) if item.session_file else "-")
        self.title_text.delete("1.0", "end")
        self.title_text.insert("1.0", item.title)
        self.refresh_preview()
        self.status_var.set("已载入选中会话")

    def refresh_preview(self) -> None:
        item = self.find_session(self.selected_session_id) if self.selected_session_id else None
        preview = build_session_preview(item.session_file if item else None)
        self.preview_text.configure(state="normal")
        self.preview_text.delete("1.0", "end")
        self.preview_text.insert("1.0", preview)
        self.preview_text.configure(state="disabled")

    def clear_editor(self) -> None:
        self.selected_session_id = None
        self.session_id_var.set("")
        self.indexed_var.set("")
        self.updated_at_var.set("")
        self.session_file_var.set("")
        self.title_text.delete("1.0", "end")
        self.preview_text.configure(state="normal")
        self.preview_text.delete("1.0", "end")
        self.preview_text.configure(state="disabled")

    def find_session(self, session_id: str | None) -> SessionItem | None:
        if not session_id:
            return None
        for item in self.sessions:
            if item.session_id == session_id:
                return item
        return None

    def restore_selected(self) -> None:
        item = self.find_session(self.selected_session_id)
        if item is None:
            return
        self.title_text.delete("1.0", "end")
        self.title_text.insert("1.0", item.title)
        self.status_var.set("标题已恢复为当前保存值")

    def save_current(self) -> None:
        item = self.find_session(self.selected_session_id)
        if item is None:
            messagebox.showwarning("未选择会话", "请先在左侧选择一个会话。")
            return

        new_title = self.title_text.get("1.0", "end").strip()
        item.title = new_title
        item.indexed = True if new_title else item.indexed

        try:
            backup_path = save_sessions(self.sessions)
        except Exception as exc:
            messagebox.showerror("保存失败", f"写入本地索引文件时出错：\n{exc}")
            return

        self.refresh_sessions()
        self.status_var.set("标题已保存")
        backup_text = f"\n\n备份文件：\n{backup_path}" if backup_path else ""
        messagebox.showinfo("保存成功", f"标题已经写入本地索引文件。{backup_text}")

    def delete_current(self) -> None:
        item = self.find_session(self.selected_session_id)
        if item is None:
            messagebox.showwarning("未选择会话", "请先在左侧选择一个会话。")
            return

        title = item.title.strip() or "(空标题)"
        has_file = item.session_file is not None and item.session_file.exists()
        confirm_text = (
            f"确定要删除这个会话吗？\n\n"
            f"标题：{title}\n"
            f"Session ID：{item.session_id}\n\n"
            f"这会移除本地标题索引。"
        )
        if has_file:
            confirm_text += "\n同时也会删除对应的本地 session 文件。"
        else:
            confirm_text += "\n当前没有找到对应的本地 session 文件。"
        confirm_text += "\n\n删除前会自动备份索引文件。"

        confirmed = messagebox.askyesno("确认删除会话", confirm_text, icon="warning")
        if not confirmed:
            return

        try:
            backup_path = save_sessions([session for session in self.sessions if session.session_id != item.session_id])
            if has_file:
                delete_session_files(item)
        except Exception as exc:
            messagebox.showerror("删除失败", f"删除会话时出错：\n{exc}")
            return

        self.selected_session_id = None
        self.refresh_sessions()
        self.status_var.set("会话已删除")
        backup_text = f"\n\n备份文件：\n{backup_path}" if backup_path else ""
        messagebox.showinfo("删除成功", f"会话已经删除。{backup_text}")

    def open_index_folder(self) -> None:
        INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
        os.startfile(str(INDEX_PATH.parent))

    def open_session_file(self) -> None:
        item = self.find_session(self.selected_session_id)
        if item is None or item.session_file is None:
            messagebox.showwarning("无法打开", "当前会话没有对应的本地 session 文件。")
            return
        os.startfile(str(item.session_file))

    def open_author_homepage(self) -> None:
        webbrowser.open(AUTHOR_URL)


def main() -> None:
    root = tk.Tk()
    SessionTitleEditor(root)
    root.mainloop()


if __name__ == "__main__":
    main()
