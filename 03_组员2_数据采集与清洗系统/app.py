import csv
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

BASE = Path(__file__).resolve().parent
OUT_DIR = BASE / "output"
CLEAN_DIR = BASE / "data" / "clean"

STEPS = [
    ("1  生成原始数据", "step1_make_raw_data.py"),
    ("2  采集网页（可选）", "step2_crawl.py"),
    ("3  清洗数据", "step3_clean.py"),
    ("4  质量报告", "step4_quality_report.py"),
    ("5  导出建表 SQL", "step5_to_mysql.py"),
]

BG = "#f3f6fb"
CARD = "#ffffff"
INK = "#10233b"
MUTED = "#64748b"
LINE = "#dbe4f0"
BLUE = "#2563eb"
NAVY = "#0b1f33"
GREEN = "#15803d"


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("数据采集与清洗系统")
        self.root.update_idletasks()
        w = min(900, self.root.winfo_screenwidth() - 80)
        h = min(680, self.root.winfo_screenheight() - 100)
        self.root.geometry(f"{w}x{h}+20+20")
        self.root.minsize(760, 600)
        self.root.maxsize(w, h)
        self.root.configure(bg=BG)
        self.busy = False
        self.q = queue.Queue()
        self.buttons = []
        self._style()
        self._build()
        self._poll()
        self._refresh_summary()

    def _style(self):
        s = ttk.Style()
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure("TButton", font=("Microsoft YaHei UI", 11), padding=(12, 9))
        s.configure("Primary.TButton", font=("Microsoft YaHei UI", 12, "bold"),
                    foreground="#ffffff", background=BLUE, padding=(16, 12))
        s.map("Primary.TButton", background=[("active", "#1d4ed8")])
        s.configure("Soft.TButton", font=("Microsoft YaHei UI", 10),
                    foreground=INK, background="#eef3fb", padding=(12, 9))
        s.map("Soft.TButton", background=[("active", "#e2ebf8")])

    def _build(self):
        header = tk.Frame(self.root, bg=NAVY, height=128)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="数据采集与清洗系统", bg=NAVY, fg="white",
                 font=("Microsoft YaHei UI", 24, "bold")).pack(anchor="w", padx=30, pady=(22, 2))
        tk.Label(header, text="组员2 · 大数据技术 · 指导教师 刘通", bg=NAVY, fg="#9fb3c8",
                 font=("Microsoft YaHei UI", 10)).pack(anchor="w", padx=32)

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=26, pady=16)

        tk.Label(body, text="从原始数据、网页采集到清洗、质量报告和建表 SQL，全流程可在这里完成。",
                 bg=BG, fg=MUTED, font=("Microsoft YaHei UI", 10)).pack(anchor="w", pady=(0, 12))

        top = tk.Frame(body, bg=BG)
        top.pack(fill="x")
        self.run_all_btn = ttk.Button(top, text="运行全部步骤", style="Primary.TButton",
                                      command=self.run_all)
        self.run_all_btn.pack(side="left")
        self.open_btn = ttk.Button(top, text="打开输出文件夹", style="Soft.TButton",
                                   command=self.open_output)
        self.open_btn.pack(side="left", padx=10)
        self.buttons.extend([self.run_all_btn, self.open_btn])

        grid = tk.Frame(body, bg=BG)
        grid.pack(fill="x", pady=12)
        for i, (label, script) in enumerate(STEPS):
            b = ttk.Button(grid, text=label, style="Soft.TButton",
                           command=lambda s=script, l=label: self.run_one(s, l))
            b.grid(row=i, column=0, sticky="ew", padx=(0, 10), pady=(0, 10))
            grid.columnconfigure(0, weight=1)
            self.buttons.append(b)

        status_card = tk.Frame(body, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        status_card.pack(fill="x", pady=(2, 10))
        self.status = tk.StringVar(value="就绪")
        tk.Label(status_card, textvariable=self.status, bg=CARD, fg=GREEN,
                 font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", padx=16, pady=(12, 2))
        self.summary = tk.StringVar(value="")
        tk.Label(status_card, textvariable=self.summary, bg=CARD, fg=MUTED,
                 font=("Microsoft YaHei UI", 9)).pack(anchor="w", padx=16, pady=(0, 12))

        log_card = tk.Frame(body, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        log_card.pack(fill="both", expand=True)
        tk.Label(log_card, text="运行日志", bg=CARD, fg=INK,
                 font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", padx=14, pady=(10, 4))
        wrap = tk.Frame(log_card, bg=CARD)
        wrap.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.log = tk.Text(wrap, bg="#fbfdff", fg="#1e293b", relief="flat",
                           font=("Consolas", 10), wrap="word", padx=10, pady=8)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        self.log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.log.insert("end", "系统已就绪。\n")
        self.log.insert("end", f"运行目录：{BASE}\n")
        self.log.insert("end", "提示：首次运行会重新生成数据，约需十几秒；“采集网页”需要联网，失败不影响后面步骤。\n")
        self.log.configure(state="disabled")

    def _set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for b in self.buttons:
            b.configure(state=state)
        self.root.configure(cursor="watch" if busy else "")

    def _append(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _poll(self):
        try:
            while True:
                kind, value = self.q.get_nowait()
                if kind == "line":
                    self._append(value)
                elif kind == "status":
                    self.status.set(value)
                elif kind == "done":
                    self._set_busy(False)
                    self._refresh_summary()
                elif kind == "error":
                    self._set_busy(False)
                    messagebox.showerror("运行失败", value)
        except queue.Empty:
            pass
        self.root.after(120, self._poll)

    def _worker(self, scripts, title):
        try:
            self.q.put(("status", f"正在执行：{title}"))
            for script, label in scripts:
                self.q.put(("line", f"\n{'=' * 64}\n{label}\n脚本：{script}\n{'=' * 64}\n"))
                proc = subprocess.Popen(
                    [sys.executable, script],
                    cwd=str(BASE),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                )
                for line in proc.stdout:
                    self.q.put(("line", line))
                code = proc.wait()
                if code != 0:
                    raise RuntimeError(f"{label} 执行失败，退出码 {code}")
            self.q.put(("line", "\n全部步骤完成。\n"))
            self.q.put(("status", "全部完成"))
        except Exception as exc:
            self.q.put(("line", f"\n[错误] {exc}\n"))
            self.q.put(("status", "执行失败"))
            self.q.put(("error", str(exc)))
        finally:
            self.q.put(("done", None))

    def run_all(self):
        if self.busy:
            return
        self._set_busy(True)
        threading.Thread(target=self._worker,
                         args=([(s, l) for l, s in STEPS], "一键全流程"),
                         daemon=True).start()

    def run_one(self, script, label):
        if self.busy:
            return
        self._set_busy(True)
        threading.Thread(target=self._worker, args=([(script, label)], label),
                         daemon=True).start()

    def open_output(self):
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(OUT_DIR))
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc))

    def _refresh_summary(self):
        try:
            with (CLEAN_DIR / "students_clean.csv").open(encoding="utf-8-sig", newline="") as f:
                students = sum(1 for _ in csv.DictReader(f))
            with (CLEAN_DIR / "scores_clean.csv").open(encoding="utf-8-sig", newline="") as f:
                scores = sum(1 for _ in csv.DictReader(f))
            self.summary.set(f"当前结果：{students} 名学生，{scores} 条成绩记录")
        except Exception:
            self.summary.set("当前结果：尚未生成，点击上方按钮开始")


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()