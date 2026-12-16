"""X-Vault :: interface."""
import os, json, time, uuid, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import customtkinter as ctk
from tkinterdnd2 import TkinterDnD, DND_FILES
from vault import Vault, wipe, category, CATS, atomic
from i18n import t, LANG

BG, CARD, ACC, RED, MUTED = "#0d0d0f", "#1c1c23", "#00d4aa", "#ff4455", "#8b8ba0"
CONF = Path(os.getenv("APPDATA", Path.home())) / "XVault" / "config2.json"
ctk.set_appearance_mode("dark")

class XVaultApp(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self):
        super().__init__(fg_color=BG)
        self.TkdndVersion = TkinterDnD._require(self)
        self.cfg = {"name": "", "lang": "pt", "vault": "", "idle": 5, "zoom": 1.0, "fails": 0, "until": 0}
        if CONF.exists(): self.cfg.update(json.loads(CONF.read_text("utf-8")))
        LANG[0] = self.cfg["lang"]
        ctk.set_widget_scaling(self.cfg["zoom"])
        self.vault = Vault(self.cfg["vault"] or "."); self.busy = False; self.page = None; self.tree = None
        self.last = time.time()
        self.title("X-Vault"); self.geometry("440x560")
        for ev in ("<Key>", "<Button>", "<Motion>"):
            self.bind_all(ev, lambda e: setattr(self, "last", time.time()), add="+")
        self.protocol("WM_DELETE_WINDOW", lambda: None if self.busy else self.destroy())
        self.attributes("-alpha", 0); self.fade(0); self.watch()
        self.login() if self.cfg["vault"] and self.vault.exists() else self.intro()

    def persist(self):
        CONF.parent.mkdir(parents=True, exist_ok=True)
        atomic(CONF, json.dumps(self.cfg).encode())

    # ── animações ──
    def fade(self, a):
        self.attributes("-alpha", min(a, 1))
        if a < 1: self.after(16, self.fade, a + .07)

    def resize(self, w, h, step=1):
        w0, h0 = self.size0 if step > 1 else (self.winfo_width(), self.winfo_height())
        self.size0 = (w0, h0)
        k = 1 - (1 - step / 14) ** 3
        self.wm_geometry(f"{int(w0 + (w - w0) * k)}x{int(h0 + (h - h0) * k)}")
        if step < 14: self.after(16, self.resize, w, h, step + 1)

    def slide(self, frame, y=40):
        if frame.winfo_exists():
            frame.place(x=0, y=y, relwidth=1, relheight=1)
            if y: self.after(15, self.slide, frame, int(y * .7))

    def typing(self, label, text, i=0):
        if label.winfo_exists():
            label.configure(text=text[:i])
            if i < len(text): self.after(18, self.typing, label, text, i + 2 if i + 1 < len(text) else len(text))

    def show(self):
        if self.page: self.page.destroy()
        self.tree = None
        self.page = ctk.CTkFrame(self, fg_color=BG)
        self.slide(self.page)
        return self.page

    def card(self, title, text=""):
        p = self.show()
        ctk.CTkLabel(p, text="◈", font=("Segoe UI", 64), text_color=ACC).pack(pady=(36, 4))
        ctk.CTkLabel(p, text=title, font=("Segoe UI", 20, "bold"), wraplength=380).pack(pady=4)
        label = ctk.CTkLabel(p, text="", text_color=MUTED, wraplength=360, height=60)
        label.pack(pady=8); self.typing(label, text)
        return p

    def button(self, parent, text, cmd, color=ACC, **pack):
        b = ctk.CTkButton(parent, text=text, command=cmd, height=42, fg_color=color,
                          hover_color="#2a2a35", text_color="#000" if color == ACC else "#fff",
                          font=("Segoe UI", 13, "bold"))
        b.pack(**(pack or {"fill": "x", "padx": 40, "pady": 6}))
        return b

    def entry(self, parent, hint, secret=False):
        e = ctk.CTkEntry(parent, placeholder_text=hint, show="●" if secret else "", height=44)
        e.pack(fill="x", padx=40, pady=6); e.focus()
        return e

    # ── introdução ──
    def intro(self):
        p = self.card(t("hello"), t("what"))
        def choose(value):
            LANG[0] = self.cfg["lang"] = "en" if value == "English" else "pt"
            self.intro()
        seg = ctk.CTkSegmentedButton(p, values=["Português", "English"], command=choose)
        seg.set("English" if LANG[0] == "en" else "Português"); seg.pack(pady=8)
        self.button(p, t("next"), self.intro_name)

    def intro_name(self):
        p = self.card(t("name")); e = self.entry(p, "")
        def go(_=None):
            self.cfg["name"] = e.get().strip() or "você"
            self.intro_password()
        e.bind("<Return>", go); self.button(p, t("next"), go)

    def intro_password(self):
        p = self.card(t("pwt"), t("pwi"))
        a, b = self.entry(p, t("pw"), True), self.entry(p, t("pw2"), True)
        def go():
            if len(a.get()) < 10 or a.get() != b.get():
                return messagebox.showwarning("X-Vault", t("badpw"))
            self.intro_place(a.get())
        self.button(p, t("next"), go)

    def intro_place(self, password):
        p = self.card(t("wheret"), t("wherei"))
        def create(base):
            if not base: return
            self.vault = Vault(Path(base) / f"{{{str(uuid.uuid4()).upper()}}}")
            def done():
                self.cfg["vault"] = str(self.vault.root); self.persist(); self.main()
            self.job(lambda: self.vault.create(password, [t(c) for c in [*CATS, "etc"]]), done)
        local = os.getenv("LOCALAPPDATA", str(Path.home()))
        self.button(p, t("auto"), lambda: create(Path(local) / "Microsoft" / "CLR_v4.0"))
        self.button(p, t("pick"), lambda: create(filedialog.askdirectory()), CARD)

    # ── login ──
    def login(self):
        self.vault.lock(); self.resize(440, 560)
        p = self.card(t("welcome", self.cfg["name"]))
        e = self.entry(p, t("pw"), True)
        msg = ctk.CTkLabel(p, text="", text_color=RED); msg.pack()
        def shake(steps=(52, 28, 48, 32, 40)):
            if steps and e.winfo_exists():
                e.pack_configure(padx=(steps[0], 80 - steps[0])); self.after(35, shake, steps[1:])
        def go(_=None):
            left = int(self.cfg["until"] - time.time())
            if left > 0: return msg.configure(text=t("wait", left))
            if self.busy: return
            password = e.get()
            def ok():
                self.cfg.update(fails=0, until=0); self.persist(); self.main()
            def fail(_):
                self.cfg["fails"] += 1
                if self.cfg["fails"] >= 5:
                    self.cfg["until"] = time.time() + min(30 * 2 ** (self.cfg["fails"] - 5), 3600)
                self.persist(); msg.configure(text=t("wrong")); e.delete(0, "end"); shake()
            self.job(lambda: self.vault.unlock(password), ok, fail)
        e.bind("<Return>", go); self.button(p, t("enter"), go)

    # ── gerenciador ──
    def main(self):
        self.resize(1040, 660); p = self.show()
        top = ctk.CTkFrame(p, fg_color="transparent"); top.pack(fill="x", padx=16, pady=12)
        ctk.CTkLabel(top, text=t("welcome", self.cfg["name"]), font=("Segoe UI", 20, "bold")).pack(side="left")
        for key, cmd, color in (("lock", self.login, RED), ("set", self.settings, CARD)):
            self.button(top, t(key), cmd, color, side="right", padx=4)
        body = ctk.CTkFrame(p, fg_color="transparent"); body.pack(fill="both", expand=True, padx=16)
        side = ctk.CTkFrame(body, fg_color=CARD, width=180); side.pack(side="left", fill="y", padx=(0, 12))
        for key, cmd in (("add", lambda: self.imports(filedialog.askopenfilenames())),
                         ("addd", lambda: self.imports([filedialog.askdirectory()])),
                         ("newf", self.new_folder), ("newt", self.editor), ("exp", self.extract),
                         ("ren", self.rename), ("del", self.delete)):
            self.button(side, t(key), cmd, RED if key == "del" else ACC, fill="x", padx=10, pady=5)
        style = ttk.Style(self); style.theme_use("clam")
        style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground="#eee",
                        rowheight=int(32 * self.cfg["zoom"]), borderwidth=0, font=("Segoe UI", 11))
        style.map("Treeview", background=[("selected", "#00796b")])
        self.tree = ttk.Treeview(body, columns=("size",))
        self.tree.heading("#0", text="X-Vault"); self.tree.heading("size", text=t("size"))
        self.tree.column("size", width=110, stretch=False, anchor="e")
        self.tree.pack(fill="both", expand=True)
        self.tree.drop_target_register(DND_FILES)
        self.tree.dnd_bind("<<Drop>>", self.drop)
        self.tree.bind("<Delete>", lambda e: self.delete()); self.tree.bind("<F2>", lambda e: self.rename())
        self.tree.bind("<Double-1>", self.open_item)
        self.tree.bind("<Button-1>", lambda e: self.tree.identify_row(e.y) or self.tree.selection_set(()))
        self.status = ctk.CTkLabel(p, text=t("drop"), text_color=MUTED); self.status.pack(pady=4)
        self.bar = ctk.CTkProgressBar(p, progress_color=ACC, mode="indeterminate")
        self.refresh()

    def refresh(self):
        if not self.tree: return
        opened = {i for i in self.walk() if self.tree.item(i, "open")}
        self.tree.delete(*self.tree.get_children())
        items = [(d, None) for d in self.vault.index["dirs"]] + [(f, v[1]) for f, v in self.vault.index["files"].items()]
        for path, size in sorted(items, key=lambda x: (x[0].count("/"), x[1] is not None, x[0].lower())):
            parent, _, name = path.rpartition("/")
            self.tree.insert(parent, "end", iid=path, open=path in opened,
                             text=("📁 " if size is None else "📄 ") + name,
                             values=("" if size is None else f"{size / 1024:,.0f} KB",))

    def walk(self, node=""):
        for i in self.tree.get_children(node):
            yield i; yield from self.walk(i)

    def selected(self):
        return next(iter(self.tree.selection()), "")

    def folder(self, item=None):
        item = self.selected() if item is None else item
        return item.rpartition("/")[0] if item in self.vault.index["files"] else item

    def job(self, work, done, fail=None):
        """Roda em segundo plano sem travar a janela."""
        self.busy = True; result = []
        def run():
            try: work(); result.append(None)
            except Exception as e: result.append(e)
        veil = ctk.CTkFrame(self, fg_color=BG)
        veil.place(relx=0, rely=0, relwidth=1, relheight=1); veil.lift()
        ctk.CTkLabel(veil, text=t("busy"), font=("Segoe UI", 18)).place(relx=.5, rely=.45, anchor="center")
        bar = ctk.CTkProgressBar(veil, mode="indeterminate", progress_color=ACC)
        bar.place(relx=.5, rely=.54, anchor="center"); bar.start()
        def check():
            if not result: return self.after(80, check)
            self.busy = False; veil.destroy()
            if result[0] is None: done()
            elif fail: fail(result[0])
            else:
                messagebox.showerror("X-Vault", str(result[0])); self.refresh()
        threading.Thread(target=run, daemon=True).start(); check()

    def finish(self):
        self.refresh(); self.status.configure(text="✔ " + t("done"), text_color=ACC)

    def drop(self, event):
        row = self.tree.identify_row(event.y_root - self.tree.winfo_rooty())
        paths = self.tk.splitlist(event.data)
        self.after(50, self.imports, paths, self.folder(row))
        return event.action if event.action != "move" else "copy"

    def imports(self, paths, target=None):
        sources = [Path(p) for p in paths if p]
        if not sources or self.busy: return
        root = self.vault.root.resolve()
        sources = [s for s in sources if s.resolve() not in (root, *root.parents) and root not in s.resolve().parents]
        target = self.folder() if target is None else target
        added = []
        def work():
            for src in sources:
                files = [f for f in src.rglob("*") if f.is_file() and not f.is_symlink()] if src.is_dir() else [src]
                for f in files:
                    rel = f.relative_to(src.parent).as_posix()
                    base = target or ("" if src.is_dir() else t(category(f.name)))
                    self.vault.add(f, f"{base}/{rel}" if base else rel)
                    added.append(f)
            self.vault.save()
        def done():
            self.finish()
            if added and messagebox.askyesno("X-Vault", t("wipeq"), default="no"):
                self.job(lambda: [wipe(f) for f in added], self.finish)
        self.job(work, done)

    def ask_name(self, initial=""):
        name = simpledialog.askstring("X-Vault", t("ask"), initialvalue=initial, parent=self) or ""
        name = name.strip().replace("/", "-").replace("\\", "-")
        return "" if name in (".", "..") else name

    def join(self, folder, name):
        return f"{folder}/{name}" if folder else name

    def new_folder(self):
        name = self.ask_name()
        if name:
            self.vault.mkdir(self.join(self.folder(), name)); self.vault.save(); self.refresh()

    def editor(self, path=None):
        folder = self.folder()
        name = path.rpartition("/")[2] if path else self.ask_name("nota.txt")
        if not name: return
        win = ctk.CTkToplevel(self); win.title(name); win.geometry("560x440"); win.after(150, win.grab_set)
        box = ctk.CTkTextbox(win); box.pack(fill="both", expand=True, padx=10, pady=10)
        if path: box.insert("1.0", b"".join(self.vault.read(path)).decode("utf-8", "replace"))
        def save():
            # cifra direto da memória para o cofre, sem arquivo aberto no disco
            data = box.get("1.0", "end-1c").encode()
            target = path or self.join(folder, name)
            old = self.vault.index["files"].pop(path, None) if path else None
            self.vault.add(data, target); self.vault.save()   # grava o novo antes de apagar o antigo
            if old: wipe(self.vault.blobs / old[0])
            win.destroy(); self.finish()
        self.button(win, t("save"), save)

    def open_item(self, _):
        item = self.selected()
        if item not in self.vault.index["files"]: return
        if item.lower().endswith((".txt", ".md")) and self.vault.index["files"][item][1] < CATS_LIMIT:
            self.editor(item)
        else: self.extract()
        return "break"

    def extract(self):
        item = self.selected()
        dest = filedialog.askdirectory()
        if not dest: return
        files = self.vault.under(item) if item else list(self.vault.index["files"])
        cut = len(item.rpartition("/")[0]) + 1 if "/" in item else 0
        self.job(lambda: [self.vault.export(p, Path(dest) / p[cut:]) for p in files], self.finish)

    def rename(self):
        item = self.selected()
        if not item: return
        parent, _, old = item.rpartition("/")
        name = self.ask_name(old)
        if name and name != old:
            self.vault.rename(item, self.join(parent, name)); self.refresh()

    def delete(self):
        item = self.selected()
        if item and messagebox.askyesno("X-Vault", t("delq", item), default="no"):
            self.job(lambda: self.vault.delete(item), self.finish)

    def settings(self):
        win = ctk.CTkToplevel(self); win.title(t("set")); win.geometry("420x520"); win.after(150, win.grab_set)
        def field(key, values, current):
            ctk.CTkLabel(win, text=t(key)).pack(pady=(10, 0))
            var = tk.StringVar(value=current)
            ctk.CTkOptionMenu(win, values=values, variable=var).pack(pady=4)
            return var
        lang = field("lang", ["pt", "en"], self.cfg["lang"])
        idle = field("idle", ["1", "5", "15", "30"], str(self.cfg["idle"]))
        zoom = field("zoom", ["1.0", "1.15", "1.3"], str(self.cfg["zoom"]))
        def save():
            self.cfg.update(lang=lang.get(), idle=int(idle.get()), zoom=float(zoom.get()))
            LANG[0] = self.cfg["lang"]; self.persist()
            ctk.set_widget_scaling(self.cfg["zoom"]); win.destroy(); self.main()
        def change():
            old = simpledialog.askstring("X-Vault", t("old"), show="●", parent=win)
            new = simpledialog.askstring("X-Vault", t("new"), show="●", parent=win) if old else None
            if not new: return
            if len(new) < 10: return messagebox.showwarning("X-Vault", t("badpw"))
            try: self.vault.change_password(old, new)
            except Exception: return messagebox.showerror("X-Vault", t("wrong"))
            messagebox.showinfo("X-Vault", t("done"))
        def panic():
            if messagebox.askyesno("X-Vault", t("panicq"), default="no", icon="warning"):
                win.destroy()
                def gone():
                    self.cfg["vault"] = ""; self.persist(); self.vault.lock(); self.resize(440, 560); self.intro()
                self.job(self.vault.destroy, gone)
        self.button(win, t("save"), save)
        self.button(win, t("chpw"), change, CARD)
        self.button(win, t("panic"), panic, RED)

    def watch(self):
        if self.vault.key and self.tree and not self.busy and time.time() - self.last > self.cfg["idle"] * 60:
            for w in self.winfo_children():
                if isinstance(w, tk.Toplevel): w.destroy()
            self.login()
        self.after(5000, self.watch)

CATS_LIMIT = 1_000_000
