import json
import os
import shutil
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    from PIL import Image
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

APP_VERSION = "v1.8.9"
REPO_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join("data", "jokes.json")
DATA_GIT_PATH = "data/jokes.json"

BG_MAIN = "#0f172a"
BG_PANEL = "#1e293b"
BG_ACCENT = "#334155"
FG_TEXT = "#e2e8f0"
FG_MUTED = "#94a3b8"
FG_LINK = "#93c5fd"


def new_joke(jokes, text, category):
    import uuid
    return {"id": "wp-" + uuid.uuid4().hex, "text": text, "category": category,
            "approved": True, "send_count": 0, "last_sent_date": None}


def _normalize_jokes(data):
    items = None
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict) and isinstance(data.get("jokes"), list):
        items = data["jokes"]
    if items is None:
        return []
    return [item if isinstance(item, dict) else {"text": str(item), "category": "General"} for item in items]


def load_jokes_with_warning(full_path=None):
    if full_path is None:
        full_path = os.path.join(REPO_DIR, DATA_PATH)
    if not os.path.exists(full_path):
        return [], None

    try:
        with open(full_path, "r", encoding="utf-8-sig") as f:
            raw = f.read()
    except OSError as exc:
        return [], f"Could not read {DATA_GIT_PATH}: {exc}. Started with an empty list."

    if not raw.strip():
        return [], f"{DATA_GIT_PATH} is empty. Started with an empty list (do not push until restored or populated)."

    try:
        data = json.loads(raw)
        return _normalize_jokes(data), None
    except json.JSONDecodeError as exc:
        bak_path = f"{full_path}.bak"
        try:
            shutil.copy2(full_path, bak_path)
            bak_note = f" Backup saved to {os.path.basename(bak_path)}."
        except OSError:
            bak_note = ""
        if "<<<<<<<" in raw or ">>>>>>>" in raw:
            return [], f"{DATA_GIT_PATH} contains Git merge conflict markers.{bak_note} Started with an empty list."
        return [], f"{DATA_GIT_PATH} has invalid JSON ({exc.msg} at line {exc.lineno}).{bak_note} Started with an empty list."


def load_jokes():
    jokes, _ = load_jokes_with_warning()
    return jokes


def save_jokes(jokes, full_path=None):
    from src.schedule_wordplay import extract_jokes
    extract_jokes(jokes)
    if full_path is None:
        full_path = os.path.join(REPO_DIR, DATA_PATH)
    parent = os.path.dirname(full_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{full_path}.tmp"
    with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(jokes, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp_path, full_path)


class UploadReviewDialog(tk.Toplevel):
    def __init__(self, parent, initial_chunks, on_import, focus_paste=False):
        super().__init__(parent)
        self.title("Upload & Review")
        self.configure(bg=BG_MAIN)
        self.on_import = on_import
        self.rows = []
        self.active_row = None
        self._syncing_editor = False

        bot = tk.Frame(self, bg=BG_MAIN)
        bot.pack(fill="x", side="bottom", padx=10, pady=10)
        tk.Button(bot, text="Add Checked", command=self.submit, bg="#2563eb", fg="white", relief="flat", padx=14, pady=5).pack(side="right")
        tk.Button(bot, text="Cancel", command=self.destroy, bg=BG_ACCENT, fg=FG_TEXT, relief="flat", padx=12, pady=5).pack(side="right", padx=(0, 8))

        top = tk.Frame(self, bg=BG_MAIN)
        top.pack(fill="x", padx=10, pady=(10, 4))
        tk.Label(
            top,
            text="Paste lines (one per row) or review OCR lines, then Merge/Split/edit/check to prep JSON:",
            bg=BG_MAIN,
            fg=FG_TEXT,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")
        tk.Button(top, text="+ Add Row", command=lambda: self.add_row(""), bg=BG_ACCENT, fg=FG_TEXT, relief="flat", padx=8).pack(side="right")

        paste_bar = tk.Frame(self, bg=BG_PANEL)
        paste_bar.pack(fill="x", padx=10, pady=(0, 6))
        self.paste_box = tk.Text(paste_bar, height=3, bg=BG_MAIN, fg=FG_TEXT, insertbackground=FG_TEXT, relief="flat", wrap="word")
        self.paste_box.pack(side="left", fill="x", expand=True, padx=6, pady=6)
        tk.Button(paste_bar, text="Add Lines to List", command=self.load_pasted_lines, bg=BG_ACCENT, fg=FG_LINK, relief="flat", padx=10, pady=6).pack(side="right", padx=(0, 8))

        editor_bar = tk.Frame(self, bg=BG_PANEL)
        editor_bar.pack(fill="x", padx=10, pady=(0, 6))
        self.joke_editor = tk.Text(editor_bar, height=4, bg=BG_MAIN, fg=FG_TEXT, insertbackground=FG_TEXT, relief="flat", wrap="word")
        self.joke_editor.pack(fill="x", expand=True, padx=6, pady=6)
        self.joke_editor.bind("<<Modified>>", self._on_editor_modified)

        list_wrap = tk.Frame(self, bg=BG_MAIN)
        list_wrap.pack(fill="both", expand=True, padx=10, pady=(0, 4))

        self.canvas = tk.Canvas(list_wrap, bg=BG_PANEL, highlightthickness=0)
        self.scroll = tk.Scrollbar(list_wrap, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=BG_PANEL)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas_win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.canvas_win, width=e.width))
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")

        for chunk in initial_chunks:
            if chunk.strip():
                self.add_row(chunk)
        if self.rows:
            self.select_row(self.rows[0])

        self._resize_to_rows()
        if focus_paste:
            self.paste_box.focus_set()

    def _resize_to_rows(self):
        self.update_idletasks()
        row_count = max(len(self.rows), 1)
        list_h = min(max(row_count * 38 + 8, 56), 340)
        self.canvas.configure(height=list_h)
        win_w = 920
        win_h = min(self.winfo_reqheight(), 780)
        self.geometry(f"{win_w}x{win_h}")

    def select_row(self, item):
        self.active_row = item
        _, entry, _ = item
        self._syncing_editor = True
        self.joke_editor.delete("1.0", tk.END)
        self.joke_editor.insert("1.0", entry.get())
        self.joke_editor.edit_modified(False)
        self._syncing_editor = False

    def _on_editor_modified(self, _event):
        if not self.joke_editor.edit_modified():
            return
        self.joke_editor.edit_modified(False)
        if self._syncing_editor or not self.active_row:
            return
        _, entry, _ = self.active_row
        if entry.winfo_exists():
            text = self.joke_editor.get("1.0", "end-1c")
            entry.delete(0, tk.END)
            entry.insert(0, text)

    def _on_row_key(self, item):
        if self.active_row is item:
            _, entry, _ = item
            self._syncing_editor = True
            self.joke_editor.delete("1.0", tk.END)
            self.joke_editor.insert("1.0", entry.get())
            self.joke_editor.edit_modified(False)
            self._syncing_editor = False

    def load_pasted_lines(self):
        raw = self.paste_box.get("1.0", tk.END)
        lines = [line.strip(" -•*\t") for line in raw.splitlines() if line.strip()]
        if not lines:
            return
        first_added = None
        for line in lines:
            item = self.add_row(line)
            if first_added is None:
                first_added = item
        self.paste_box.delete("1.0", tk.END)
        if first_added:
            self.select_row(first_added)
        self._resize_to_rows()

    def add_row(self, text):
        row_frame = tk.Frame(self.inner, bg=BG_PANEL)
        row_frame.pack(fill="x", padx=6, pady=4)

        var = tk.BooleanVar(value=bool(text.strip()))
        tk.Checkbutton(row_frame, variable=var, bg=BG_PANEL, activebackground=BG_PANEL).pack(side="left")

        entry = tk.Entry(row_frame, bg=BG_MAIN, fg=FG_TEXT, insertbackground=FG_TEXT, relief="flat")
        entry.insert(0, text)
        entry.pack(side="left", fill="x", expand=True, padx=6, ipady=4)

        item_ref = [var, entry, row_frame]
        entry.bind("<FocusIn>", lambda _e, it=item_ref: self.select_row(it))
        entry.bind("<KeyRelease>", lambda _e, it=item_ref: self._on_row_key(it))

        tk.Button(row_frame, text="Merge", command=lambda it=item_ref: self.merge_up(it), bg=BG_ACCENT, fg=FG_LINK, relief="flat", padx=6).pack(side="left", padx=2)
        tk.Button(row_frame, text="Split", command=lambda e=entry: self.split_entry(e), bg=BG_ACCENT, fg=FG_LINK, relief="flat", padx=6).pack(side="left", padx=2)
        tk.Button(row_frame, text="x", command=lambda it=item_ref: self.remove_row(it), bg=BG_ACCENT, fg="#f87171", relief="flat", padx=6).pack(side="left")
        self.rows.append(item_ref)
        self._resize_to_rows()
        return item_ref

    def merge_up(self, item):
        idx = self.rows.index(item)
        if idx == 0:
            return
        prev_item = self.rows[idx - 1]
        _, prev_entry, _ = prev_item
        _, cur_entry, cur_frame = item
        left = prev_entry.get().strip()
        right = cur_entry.get().strip()
        combined = f"{left} {right}".strip() if (left and right) else (left or right)
        prev_entry.delete(0, tk.END)
        prev_entry.insert(0, combined)
        cur_frame.destroy()
        self.rows.pop(idx)
        self.select_row(prev_item)
        self._resize_to_rows()

    def split_entry(self, entry):
        val = entry.get()
        pos = entry.index(tk.INSERT)
        left, right = val[:pos].strip(), val[pos:].strip()
        if not left or not right:
            parts = [p.strip() for p in val.split(" / ", 1)]
            if len(parts) == 2:
                left, right = parts
        if left and right:
            entry.delete(0, tk.END)
            entry.insert(0, left)
            new_item = self.add_row(right)
            self.select_row(new_item)
            self._resize_to_rows()

    def remove_row(self, item):
        idx = self.rows.index(item) if item in self.rows else -1
        _, _, frame = item
        frame.destroy()
        if idx != -1:
            self.rows.pop(idx)
        if self.active_row is item:
            self.active_row = None
            if self.rows:
                self.select_row(self.rows[min(idx, len(self.rows) - 1)])
            else:
                self._syncing_editor = True
                self.joke_editor.delete("1.0", tk.END)
                self.joke_editor.edit_modified(False)
                self._syncing_editor = False
        self._resize_to_rows()

    def submit(self):
        selected = [entry.get().strip() for var, entry, _ in self.rows if var.get() and entry.get().strip()]
        if not selected and self.paste_box.get("1.0", tk.END).strip():
            self.load_pasted_lines()
            selected = [entry.get().strip() for var, entry, _ in self.rows if var.get() and entry.get().strip()]
        if not selected:
            messagebox.showinfo(
                "How to Add Lines",
                "Paste lines into the top box or click '+ Add Row', make sure items are checked, and click 'Add Checked'.",
                parent=self,
            )
            return
        self.on_import(selected)
        self.destroy()


class JokesAdminApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"WordPlay Admin — {APP_VERSION}")
        self.geometry("960x580")
        self.configure(bg=BG_MAIN)

        self.jokes, self.load_warning = load_jokes_with_warning()
        self.last_deleted = None
        self.sort_reverse = False
        self.sort_col = "text"

        self._build_ui()
        self.refresh_table()

        if self.load_warning:
            self.set_status("Loaded with warning (see popup)")
            messagebox.showwarning("JSON Load Warning", self.load_warning)

    def _build_ui(self):
        style = ttk.Style(self)
        style.theme_use("default")
        style.configure("Treeview", background=BG_PANEL, fieldbackground=BG_PANEL, foreground=FG_TEXT, rowheight=28, borderwidth=0)
        style.configure("Treeview.Heading", background=BG_ACCENT, foreground=FG_LINK, relief="flat")
        style.map("Treeview", background=[("selected", "#2563eb")])

        top = tk.Frame(self, bg=BG_MAIN)
        top.pack(fill="x", padx=12, pady=(10, 6))

        tk.Label(top, text="Filter:", bg=BG_MAIN, fg=FG_MUTED).pack(side="left")
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self.refresh_table())
        tk.Entry(top, textvariable=self.filter_var, width=24, bg=BG_PANEL, fg=FG_TEXT, insertbackground=FG_TEXT, relief="flat").pack(side="left", padx=(6, 10), ipady=3)

        tk.Button(top, text="Add Joke", command=self.add_joke, bg="#2563eb", fg="white", relief="flat", padx=10, pady=4).pack(side="left", padx=2)
        tk.Button(top, text="Save Edit", command=self.edit_joke, bg=BG_ACCENT, fg=FG_TEXT, relief="flat", padx=10, pady=4).pack(side="left", padx=2)
        tk.Button(top, text="Delete", command=self.delete_joke, bg=BG_ACCENT, fg="#f87171", relief="flat", padx=10, pady=4).pack(side="left", padx=2)
        self.undo_btn = tk.Button(top, text="Undo Delete", command=self.undo_delete, bg=BG_ACCENT, fg=FG_LINK, relief="flat", padx=10, pady=4, state="disabled")
        self.undo_btn.pack(side="left", padx=2)

        tk.Button(top, text="OCR Upload", command=self.ocr_upload, bg=BG_ACCENT, fg=FG_LINK, relief="flat", padx=10, pady=4).pack(side="right")
        tk.Button(top, text="Paste Lines", command=self.paste_lines, bg=BG_ACCENT, fg=FG_LINK, relief="flat", padx=10, pady=4).pack(side="right", padx=(0, 6))

        editor = tk.Frame(self, bg=BG_PANEL)
        editor.pack(fill="x", padx=12, pady=4)
        tk.Label(editor, text="Joke:", bg=BG_PANEL, fg=FG_MUTED).pack(side="left", padx=(8, 4))
        self.joke_entry = tk.Entry(editor, bg=BG_MAIN, fg=FG_TEXT, insertbackground=FG_TEXT, relief="flat")
        self.joke_entry.pack(side="left", fill="x", expand=True, padx=4, pady=6, ipady=4)

        tk.Label(editor, text="Category:", bg=BG_PANEL, fg=FG_MUTED).pack(side="left", padx=(6, 4))
        self.cat_entry = tk.Entry(editor, width=16, bg=BG_MAIN, fg=FG_TEXT, insertbackground=FG_TEXT, relief="flat")
        self.cat_entry.insert(0, "Wordplay")
        self.cat_entry.pack(side="left", padx=(0, 8), pady=6, ipady=4)

        cols = ("idx", "category", "text")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("idx", text="#", command=lambda: self.sort_by("idx"))
        self.tree.heading("category", text="Category", command=lambda: self.sort_by("category"))
        self.tree.heading("text", text="Joke", command=lambda: self.sort_by("text"))
        self.tree.column("idx", width=55, anchor="center", stretch=False)
        self.tree.column("category", width=140, stretch=False)
        self.tree.column("text", width=720, stretch=True)
        self.tree.pack(fill="both", expand=True, padx=12, pady=6)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        bottom = tk.Frame(self, bg=BG_ACCENT)
        bottom.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value=f"Ready ({APP_VERSION}) | {len(self.jokes)} jokes")
        tk.Label(bottom, textvariable=self.status_var, bg=BG_ACCENT, fg=FG_TEXT, padx=10, pady=6).pack(side="left")
        tk.Button(bottom, text="Git Push", command=self.git_push, bg="#16a34a", fg="white", relief="flat", padx=14, pady=4).pack(side="right", padx=8, pady=4)

    def set_status(self, msg):
        self.status_var.set(f"{msg}  |  {len(self.jokes)} jokes  |  {APP_VERSION}")

    def is_duplicate(self, text, ignore_index=None):
        norm = " ".join(text.lower().split())
        for i, item in enumerate(self.jokes):
            if ignore_index is not None and i == ignore_index:
                continue
            if " ".join(item.get("text", "").lower().split()) == norm:
                return True
        return False

    def refresh_table(self):
        query = self.filter_var.get().strip().lower()
        indexed = list(enumerate(self.jokes))
        if query:
            indexed = [(i, j) for i, j in indexed if query in j.get("text", "").lower() or query in j.get("category", "").lower()]

        if self.sort_col == "idx":
            indexed.sort(key=lambda pair: pair[0], reverse=self.sort_reverse)
        elif self.sort_col == "category":
            indexed.sort(key=lambda pair: pair[1].get("category", "").lower(), reverse=self.sort_reverse)
        else:
            indexed.sort(key=lambda pair: pair[1].get("text", "").lower(), reverse=self.sort_reverse)

        self.tree.delete(*self.tree.get_children())
        for orig_idx, item in indexed:
            self.tree.insert("", "end", iid=str(orig_idx), values=(orig_idx + 1, item.get("category", "General"), item.get("text", "")))
        self.set_status("Loaded")

    def sort_by(self, col):
        if self.sort_col == col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = col
            self.sort_reverse = False
        self.refresh_table()

    def on_select(self, _event):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        item = self.jokes[idx]
        self.joke_entry.delete(0, tk.END)
        self.joke_entry.insert(0, item.get("text", ""))
        self.cat_entry.delete(0, tk.END)
        self.cat_entry.insert(0, item.get("category", "General"))

    def add_joke(self):
        text = self.joke_entry.get().strip()
        cat = self.cat_entry.get().strip() or "Wordplay"
        if not text:
            self.set_status("Enter a joke first")
            return
        if self.is_duplicate(text):
            messagebox.showwarning("Duplicate", "That joke already exists.")
            return
        self.jokes.append(new_joke(self.jokes, text, cat))
        save_jokes(self.jokes)
        self.load_warning = None
        self.joke_entry.delete(0, tk.END)
        self.refresh_table()
        self.set_status("Added 1 joke")

    def edit_joke(self):
        sel = self.tree.selection()
        if not sel:
            self.set_status("Select a joke to edit")
            return
        idx = int(sel[0])
        text = self.joke_entry.get().strip()
        cat = self.cat_entry.get().strip() or "Wordplay"
        if not text:
            self.set_status("Joke text cannot be empty")
            return
        if self.is_duplicate(text, ignore_index=idx):
            messagebox.showwarning("Duplicate", "Another joke already has that text.")
            return
        self.jokes[idx].update({"text": text, "category": cat})
        save_jokes(self.jokes)
        self.load_warning = None
        self.refresh_table()
        self.set_status(f"Saved edit locally for #{idx + 1} — use Git Push to publish")

    def delete_joke(self):
        sel = self.tree.selection()
        if not sel:
            self.set_status("Select a joke to delete")
            return
        idx = int(sel[0])
        preview = self.jokes[idx].get("text", "")[:70]
        if not messagebox.askyesno("Confirm Delete", f"Delete joke #{idx + 1}?\n\n{preview}"):
            return
        self.last_deleted = (idx, self.jokes.pop(idx))
        self.undo_btn.config(state="normal")
        save_jokes(self.jokes)
        self.refresh_table()
        self.set_status(f"Deleted #{idx + 1} (Undo available)")

    def undo_delete(self):
        if not self.last_deleted:
            return
        idx, item = self.last_deleted
        self.jokes.insert(min(idx, len(self.jokes)), item)
        self.last_deleted = None
        self.undo_btn.config(state="disabled")
        save_jokes(self.jokes)
        self.refresh_table()
        self.set_status("Restored deleted joke")

    def paste_lines(self):
        cat = self.cat_entry.get().strip() or "Wordplay"
        UploadReviewDialog(self, [], lambda items: self._add_items(items, cat), focus_paste=True)

    def ocr_upload(self):
        if not OCR_AVAILABLE:
            messagebox.showerror("Missing Dependency", "Install pillow and pytesseract (plus Tesseract OCR) to use OCR.")
            return
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp")])
        if not path:
            return
        try:
            raw_text = pytesseract.image_to_string(Image.open(path))
        except Exception as exc:
            messagebox.showerror("OCR Error", str(exc))
            return

        chunks = [line.strip(" -•*\t") for line in raw_text.splitlines() if line.strip()]
        cat = self.cat_entry.get().strip() or "Wordplay"
        UploadReviewDialog(self, chunks, lambda items: self._add_items(items, cat), focus_paste=False)

    def _add_items(self, items, category):
        added = 0
        skipped = 0
        for text in items:
            if self.is_duplicate(text):
                skipped += 1
                continue
            self.jokes.append(new_joke(self.jokes, text, category))
            added += 1
        if added:
            save_jokes(self.jokes)
            self.load_warning = None
            self.refresh_table()
        self.set_status(f"Added {added} joke(s), skipped {skipped} duplicate(s)")

    def _run_git(self, args, check=True, env=None, extra_args=None):
        cmd = ["git", *(extra_args or []), *args]
        kwargs = {
            "cwd": REPO_DIR,
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "check": check,
        }
        if env is not None:
            kwargs["env"] = env
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        return subprocess.run(cmd, **kwargs)

    def _in_rebase(self):
        git_dir = os.path.join(REPO_DIR, ".git")
        return os.path.isdir(os.path.join(git_dir, "rebase-merge")) or os.path.isdir(os.path.join(git_dir, "rebase-apply"))

    def _stash_tracked_if_dirty(self, env):
        # Only stash tracked changes so untracked scripts (e.g. jokes_admin.py) are left intact.
        dirty = self._run_git(["status", "--porcelain", "--untracked-files=no"], env=env).stdout.strip()
        if not dirty:
            return False
        before = self._run_git(["rev-parse", "--verify", "-q", "refs/stash"], check=False, env=env).stdout.strip()
        self._run_git(["stash", "push", "-m", f"auto-sync ({APP_VERSION})"], env=env)
        after = self._run_git(["rev-parse", "--verify", "-q", "refs/stash"], check=False, env=env).stdout.strip()
        return bool(after and after != before)

    def _pop_stash_safely(self, stashed, env):
        if not stashed:
            return None
        pop = self._run_git(["stash", "pop"], check=False, env=env)
        if pop.returncode != 0:
            return (pop.stderr or pop.stdout or "Could not re-apply stashed changes.").strip()
        return None

    def _format_git_error(self, stage, detail):
        low = detail.lower()
        if "authentication failed" in low or "could not read username" in low or "permission denied" in low or "terminal prompts disabled" in low:
            return (
                f"Git {stage} failed due to authentication.\n"
                "Configure a GitHub PAT / SSH key or Git Credential Manager, then click Git Push again.\n\n"
                f"Git output:\n{detail}"
            )
        if "conflict" in low or "could not apply" in low:
            return (
                f"Merge conflict in {DATA_GIT_PATH} during {stage}.\n"
                "Resolve conflict markers in data/jokes.json, run 'git add data/jokes.json' and 'git rebase --continue', then click Git Push.\n\n"
                f"Git output:\n{detail}"
            )
        if "non-fast-forward" in low or "fetch first" in low or "rejected" in low:
            return (
                f"Git {stage} was rejected because the remote branch has newer commits.\n"
                "Click Git Push again to sync automatically or resolve in a terminal.\n\n"
                f"Git output:\n{detail}"
            )
        if "not a git repository" in low:
            return (
                f"Folder is not a Git repository: {REPO_DIR}\n"
                "Initialize or clone the repository here first.\n\n"
                f"Git output:\n{detail}"
            )
        return f"Git {stage} failed:\n\n{detail}"

    def git_push(self):
        if self.load_warning or not self.jokes:
            messagebox.showerror("Cannot publish", "Restore a valid nonempty database before pushing.")
            return
        try:
            save_jokes(self.jokes)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Cannot publish", str(exc))
            return
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GIT_EDITOR"] = "true"
        stashed = False
        stage = "rebase check"
        try:
            if self._in_rebase():
                stage = "rebase --continue"
                self._run_git(["rebase", "--continue"], env=env, extra_args=["-c", "core.editor=true"])

            # Stage and commit data/jokes.json BEFORE stashing any unrelated tracked edits.
            stage = "stage"
            self._run_git(["add", "--", DATA_GIT_PATH], env=env)
            staged = self._run_git(["diff", "--cached", "--name-only", "--", DATA_GIT_PATH], env=env)
            if staged.stdout.strip():
                stage = "commit"
                self._run_git(["commit", "-m", f"Update jokes ({APP_VERSION})", "--", DATA_GIT_PATH], env=env)

            stage = "push"
            push = self._run_git(["push"], check=False, env=env)
            if push.returncode != 0:
                err_low = (push.stderr or push.stdout or "").lower()
                if "no upstream branch" in err_low or "has no upstream" in err_low:
                    branch = self._run_git(["rev-parse", "--abbrev-ref", "HEAD"], env=env).stdout.strip()
                    push = self._run_git(["push", "-u", "origin", branch], check=False, env=env)
                elif "non-fast-forward" in err_low or "fetch first" in err_low or "rejected" in err_low:
                    stage = "stash"
                    stashed = self._stash_tracked_if_dirty(env)
                    stage = "pull --rebase"
                    self._run_git(["pull", "--rebase"], env=env, extra_args=["-c", "core.editor=true"])
                    stage = "push"
                    push = self._run_git(["push"], check=False, env=env)

            stash_err = self._pop_stash_safely(stashed, env)
            stashed = False

            if push.returncode != 0:
                detail = (push.stderr or push.stdout or f"Exit code {push.returncode}").strip()
                msg = self._format_git_error("push", detail)
                self.set_status(f"Git push failed: {detail.splitlines()[-1]}")
                messagebox.showerror("Git Push Failed", msg)
                return

            if stash_err:
                self.set_status("Pushed, but stash pop had conflicts")
                messagebox.showwarning("Stash Conflict", f"Changes were pushed, but restoring your stash hit a conflict:\n\n{stash_err}")
                return

            self.set_status("Git push succeeded")
        except subprocess.CalledProcessError as exc:
            stash_err = self._pop_stash_safely(stashed, env)
            detail = (exc.stderr or exc.stdout or str(exc)).strip()
            if stash_err:
                detail = f"{detail}\n\nStash restore error:\n{stash_err}"
            msg = self._format_git_error(stage, detail)
            self.set_status(f"Git {stage} failed: {detail.splitlines()[-1] if detail else exc}")
            messagebox.showerror("Git Push Failed", msg)
        except Exception as exc:
            self._pop_stash_safely(stashed, env)
            self.set_status(f"Git push failed: {exc}")
            messagebox.showerror("Git Push Failed", str(exc))


if __name__ == "__main__":
    JokesAdminApp().mainloop()
