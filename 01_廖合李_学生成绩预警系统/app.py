                       
"""基于机器学习的学生成绩预警系统 —— 分析端应用

数据来源：采集及清洗环节产出的课程级明细（607 学生 × 6 门课 = 3642 条）
与 学生级汇总（607 条）。

模型：课程级逻辑回归（按学生分组划分评估），再把课程级概率聚合为学生级风险。
"""
import csv
import io
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pymysql
from flask import (Flask, flash, redirect, render_template, request,
                   send_file, session, url_for)
from pymysql.cursors import DictCursor
from werkzeug.security import check_password_hash, generate_password_hash

MYSQL_CONFIG = {
    "host": os.environ.get("WARN_DB_HOST", "127.0.0.1"),
    "port": int(os.environ.get("WARN_DB_PORT", "3307")),
    "user": os.environ.get("WARN_DB_USER", "warning_app"),
    "password": os.environ.get("WARN_DB_PASSWORD", "Warning@2027"),
    "database": os.environ.get("WARN_DB_NAME", "warning_test"),
    "charset": "utf8mb4",
    "cursorclass": DictCursor,
    "autocommit": False,
    "connect_timeout": 5,
}

def _translate_sql(sql):
    """把旧版 SQL 方言转成 MySQL 方言。"""
    s = sql.strip()
    s = re.sub(r"\bINSERT\s+OR\s+REPLACE\b", "REPLACE", s, flags=re.I)
    s = re.sub(
        r"ON\s+CONFLICT\s*\([^)]*\)\s+DO\s+UPDATE\s+SET",
        "ON DUPLICATE KEY UPDATE",
        s,
        flags=re.I,
    )
    s = re.sub(r"\bexcluded\.([A-Za-z_]\w*)", r"VALUES(\1)", s, flags=re.I)
    s = re.sub(r"\bAUTOINCREMENT\b", "AUTO_INCREMENT", s, flags=re.I)
    return s.replace("?", "%s")

class MySQLConnection:
    """对 PyMySQL 连接的薄包装，保持原应用的 execute/commit/close 用法。"""

    def __init__(self):
        self._conn = pymysql.connect(**MYSQL_CONFIG)

    def execute(self, sql, params=None):
        cursor = self._conn.cursor()
        cursor.execute(_translate_sql(sql), params or ())
        return cursor

    def executemany(self, sql, seq_of_params):
        cursor = self._conn.cursor()
        cursor.executemany(_translate_sql(sql), seq_of_params)
        return cursor

    def executescript(self, script):
        """逐条执行建表语句；MySQL 驱动不支持一次执行多语句。"""
        for statement in script.split(";"):
            statement = statement.strip()
            if statement:
                cursor = self._conn.cursor()
                cursor.execute(_translate_sql(statement))

    def cursor(self):
        return self._conn.cursor()

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "ml"))

import data_utils as du                        
import train_model                             
from services import charts                    

DATA_DIR = BASE / "data"
MODEL_PATH = BASE / "models" / "best_model.joblib"
METRICS_PATH = BASE / "models" / "metrics.json"
UPLOAD_DIR = DATA_DIR / "uploads"

LEVELS = ["高风险", "中风险", "低风险", "正常"]
LEVEL_BADGE = {"高风险": "badge-high", "中风险": "badge-mid",
               "低风险": "badge-low", "正常": "badge-ok"}
LEVEL_COLOR = {"高风险": "#dc2626", "中风险": "#f59e0b",
               "低风险": "#2563eb", "正常": "#16a34a"}

app = Flask(__name__)
app.secret_key = "student-warning-analysis-2024"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

                                                                       
ADMIN_ID = "202414730125"                      
LOGIN_PASSWORD = "liaoheli123"                         

_model_cache = {"mtime": None, "model": None}

                                                                      
def get_conn():
    return MySQLConnection()

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    student_id VARCHAR(32) PRIMARY KEY,
    name VARCHAR(64), gender VARCHAR(8), class_name VARCHAR(64),
    major VARCHAR(64), grade VARCHAR(32),
    course_count INT DEFAULT 0,
    avg_score DOUBLE, min_score DOUBLE, fail_count INT DEFAULT 0,
    absent_count INT DEFAULT 0,
    avg_attendance DOUBLE, total_online_min DOUBLE,
    risk_label INT DEFAULT 0,
    risk_prob DOUBLE, expect_fail DOUBLE, risk_level VARCHAR(16),
    risk_courses TEXT, main_factors TEXT,
    credit2 DOUBLE, minutes DOUBLE, think_credit DOUBLE, vol_credit DOUBLE,
    updated_at VARCHAR(32),
    KEY idx_students_level (risk_level)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS scores (
    id INT PRIMARY KEY AUTO_INCREMENT,
    student_id VARCHAR(32) NOT NULL,
    course_id VARCHAR(32) NOT NULL,
    course_name VARCHAR(128), term VARCHAR(32), credit DOUBLE,
    usual_score DOUBLE, final_score DOUBLE, total_score DOUBLE,
    absent INT DEFAULT 0,
    attendance INT, absence INT, homework INT, online_min DOUBLE,
    gender VARCHAR(8), class_name VARCHAR(64), name VARCHAR(64),
    passed INT, at_risk INT,
    risk_prob DOUBLE, risk_level VARCHAR(16), main_factors TEXT,
    UNIQUE KEY uq_scores_student_course (student_id, course_id),
    KEY idx_scores_student (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS warnings (
    id INT PRIMARY KEY AUTO_INCREMENT,
    student_id VARCHAR(32) NOT NULL UNIQUE,
    risk_level VARCHAR(16), risk_prob DOUBLE,
    risk_courses TEXT, main_factors TEXT,
    status VARCHAR(16) DEFAULT '待处理',
    note TEXT,
    created_at VARCHAR(32), updated_at VARCHAR(32), handled_at VARCHAR(32)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(64) UNIQUE, password_hash VARCHAR(255),
    `role` VARCHAR(16), display_name VARCHAR(64)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

SCORE_COLUMNS = ["student_id", "course_id", "course_name", "term", "credit",
                 "usual_score", "final_score", "total_score", "absent",
                 "attendance", "absence", "homework", "online_min",
                 "gender", "class_name", "name"]

def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.execute("DELETE FROM users WHERE username IN ('admin', 'teacher')")
    conn.execute(
        "REPLACE INTO users(username, password_hash, `role`, display_name) VALUES(?,?,?,?)",
        (ADMIN_ID, generate_password_hash(LOGIN_PASSWORD), "管理员", "廖合李"))
    conn.commit()

    empty = conn.execute("SELECT COUNT(*) c FROM students").fetchone()["c"] == 0
    if empty and (DATA_DIR / "students.csv").exists():
        seed_from_csv(conn)
    conn.close()

def seed_from_csv(conn):
    """首次启动时把 data 目录下的 csv 灌进库，并跑一次预测。"""
    students = pd.read_csv(DATA_DIR / "students.csv", encoding="utf-8-sig")
    scores = pd.read_csv(DATA_DIR / "scores.csv", encoding="utf-8-sig")
    students["student_id"] = students["student_id"].astype(str)
    scores["student_id"] = scores["student_id"].astype(str)
    conn.executemany(
        "REPLACE INTO students(student_id,name,gender,class_name,major,grade,"
        "course_count,avg_score,min_score,fail_count,absent_count,avg_attendance,"
        "total_online_min,risk_label,credit2,minutes,think_credit,vol_credit) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [tuple(r) for r in students[[
            "student_id", "name", "gender", "class_name", "major", "grade",
            "course_count", "avg_score", "min_score", "fail_count",
            "absent_count", "avg_attendance", "total_online_min", "risk_label",
            "credit2", "minutes", "think_credit", "vol_credit"]].itertuples(index=False)])
    conn.executemany(
        "REPLACE INTO scores(student_id,course_id,course_name,term,credit,"
        "usual_score,final_score,total_score,absent,attendance,absence,homework,"
        "online_min,gender,class_name,name,passed,at_risk) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [tuple(r) for r in scores[[
            "student_id", "course_id", "course_name", "term", "credit",
            "usual_score", "final_score", "total_score", "absent", "attendance",
            "absence", "homework", "online_min", "gender", "class_name", "name",
            "passed", "at_risk"]].itertuples(index=False)])
    conn.commit()
    refresh_predictions(conn)

                                                                     
def load_model():
    if not MODEL_PATH.exists():
        return None
    mtime = MODEL_PATH.stat().st_mtime
    if _model_cache["mtime"] != mtime:
        _model_cache["model"] = joblib.load(MODEL_PATH)
        _model_cache["mtime"] = mtime
    return _model_cache["model"]

def load_metrics():
    if not METRICS_PATH.exists():
        return None
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))

def level_of(prob, thresholds):
    if prob is None or (isinstance(prob, float) and np.isnan(prob)):
        return "正常"
    if prob >= thresholds["high"]:
        return "高风险"
    if prob >= thresholds["mid"]:
        return "中风险"
    if prob >= thresholds["low"]:
        return "低风险"
    return "正常"

                                                 
FACTOR_TEXT = {
    "attendance": ("出勤", "偏少"),
    "absence": ("缺勤", "偏多"),
    "homework": ("作业提交", "偏少"),
    "online_min": ("在线学习", "偏短"),
    "prior_avg": ("上学期均分", "偏低"),
    "credit": ("课程学分", "偏重"),
}
BAD_LOW = {"attendance", "homework", "online_min", "prior_avg"}
BAD_HIGH = {"absence", "credit"}

def explain(df, top_n=3):
    """用标准化偏离（z 分数）找出每个课程记录中"升高风险"的突出因素。

    只保留方向与风险一致的那一侧（如出勤偏低、缺勤偏高），避免把有利表现
    也列成"风险因素"。这是规则化归因：反映该生哪里明显偏离常态，
    不等同于模型的特征贡献（后者需 SHAP），论文中已作说明。
    页面只写“作业提交 0 次，偏少”这种事实 + 方向，不出现 σ、平均、标准差。
    """
    stats = {}
    for col in FACTOR_TEXT:
        s = df[col].astype(float)
        stats[col] = (s.mean(), s.std(ddof=0) or 1.0)
    out = []
    for _, row in df.iterrows():
        items = []
        for col, (label, qualifier) in FACTOR_TEXT.items():
            v = row.get(col)
            if v is None or (isinstance(v, float) and np.isnan(v)):
                continue
            mean, std = stats[col]
            z = (float(v) - mean) / std
            bad = (z < 0 and col in BAD_LOW) or (z > 0 and col in BAD_HIGH)
            if not bad or abs(z) < 0.5:
                continue
            items.append((abs(z), f"{label} {_fmt_val(col, v)}，{qualifier}"))
        items.sort(reverse=True)
        out.append("；".join(t for _, t in items[:top_n]) or "各项表现比较平稳")
    return out

def _fmt_val(col, v):
    if col in ("attendance", "absence", "homework"):
        return f"{int(round(float(v)))} 次"
    if col == "online_min":
        return f"{float(v):.0f} 分钟"
    if col == "prior_avg":
        return f"{float(v):.1f} 分"
    if col == "credit":
        return f"{float(v):.1f} 学分"
    return f"{float(v):.2f}"

def refresh_predictions(conn=None):
    """重算全部课程记录的挂科概率，并同步学生级风险与预警名单。"""
    own = conn is None
    conn = conn or get_conn()
    model, metrics = load_model(), load_metrics()
    if model is None or metrics is None:
        if own:
            conn.close()
        return 0

    df = pd.DataFrame(conn.execute("SELECT * FROM scores").fetchall())
    if df.empty:
        if own:
            conn.close()
        return 0
    df["student_id"] = df["student_id"].astype(str)
    df = du.add_prior_avg(df)
    prob = model.predict_proba(df[du.FEATURES])[:, 1]

    course_thr = metrics["thresholds"]["course"]
    stu_thr = metrics["thresholds"]["student"]
    df["risk_prob"] = prob
    df["risk_level"] = [level_of(p, course_thr) for p in prob]
    df["main_factors"] = explain(df)

    conn.executemany(
        "UPDATE scores SET risk_prob=?, risk_level=?, main_factors=? WHERE id=?",
        [(round(float(r.risk_prob), 4), r.risk_level, r.main_factors, int(r.id))
         for r in df.itertuples()])

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    rows = []
    for sid, g in df.groupby("student_id"):
        p = float(g["risk_prob"].mean())
        top = g.sort_values("risk_prob", ascending=False).iloc[0]
        high_courses = g[g["risk_level"] == "高风险"].sort_values(
            "risk_prob", ascending=False)["course_name"].tolist()
        mid_courses = g[g["risk_level"] == "中风险"].sort_values(
            "risk_prob", ascending=False)["course_name"].tolist()
        risky = high_courses[:3] if high_courses else mid_courses[:2]
        rows.append((
            round(p, 4), round(float(g["risk_prob"].sum()), 2), level_of(p, stu_thr),
            "、".join(risky), top["main_factors"], now, sid))
    conn.executemany(
        "UPDATE students SET risk_prob=?, expect_fail=?, risk_level=?, risk_courses=?, "
        "main_factors=?, updated_at=? WHERE student_id=?", rows)

                               
    warn = [r for r in rows if r[2] in ("高风险", "中风险")]
    conn.executemany(
        "INSERT INTO warnings(student_id, risk_level, risk_prob, risk_courses, "
        "main_factors, status, created_at, updated_at) VALUES(?,?,?,?,?,'待处理',?,?) "
        "ON DUPLICATE KEY UPDATE risk_level=VALUES(risk_level), "
        "risk_prob=VALUES(risk_prob), risk_courses=VALUES(risk_courses), "
        "main_factors=VALUES(main_factors), updated_at=VALUES(updated_at)",
        [(r[6], r[2], r[0], r[3], r[4], now, now) for r in warn])
    keep = [r[6] for r in warn]
    if keep:
        marks = ",".join("?" * len(keep))
        conn.execute(f"DELETE FROM warnings WHERE status='待处理' AND student_id NOT IN ({marks})", keep)
    else:
        conn.execute("DELETE FROM warnings WHERE status='待处理'")
    conn.commit()
    if own:
        conn.close()
    return len(warn)

                                                                     
def login_required(view):
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper

def admin_required(view):
    """管理员专用页面：学生登录后只能看自己的档案。"""
    def wrapper(*args, **kwargs):
        u = session.get("user")
        if not u:
            return redirect(url_for("login"))
        if u.get("role") != "管理员":
            flash("该页面仅管理员可访问", "error")
            return redirect(url_for("student_detail", sid=u.get("sid")))
        return view(*args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper

@app.context_processor
def inject_globals():
    return {"LEVEL_BADGE": LEVEL_BADGE, "LEVEL_COLOR": LEVEL_COLOR,
            "LEVELS": LEVELS, "user": session.get("user")}

def paginate(items, page, per_page=20):
    total = len(items)
    pages = max(1, (total + per_page - 1) // per_page)
    page = min(max(1, page), pages)
    start = (page - 1) * per_page
    return items[start:start + per_page], page, pages, total

def csv_response(rows, headers, filename):
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    return send_file(io.BytesIO(data), mimetype="text/csv",
                     as_attachment=True, download_name=filename)

def xlsx_response(rows, headers, filename, text_cols=(0,)):
    """导出 xlsx。学号等列按文本写出，Excel 打开不会变成科学计数法。"""
    from services.xlsx import write_xlsx
    buf = io.BytesIO()
    write_xlsx(buf, Path(filename).stem, headers, rows, text_cols=text_cols)
    buf.seek(0)
    return send_file(
        buf,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True, download_name=filename)

                                                                     
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_conn()
        row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if row and check_password_hash(row["password_hash"], password):
            conn.close()
            session["user"] = {"username": row["username"],
                               "role": row["role"],
                               "name": row["display_name"],
                               "sid": row["username"]}
            return redirect(url_for("dashboard"))
                              
        if username.isdigit() and password == LOGIN_PASSWORD:
            stu = conn.execute(
                "SELECT student_id, name, class_name FROM students WHERE student_id=?",
                (username,)).fetchone()
            if stu:
                conn.close()
                session["user"] = {"username": stu["student_id"],
                                   "role": "学生",
                                   "name": stu["name"],
                                   "sid": stu["student_id"]}
                return redirect(url_for("student_detail", sid=stu["student_id"]))
        conn.close()
        flash("用户名或密码错误", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def dashboard():
    u = session.get("user") or {}
    if u.get("role") == "学生":
        return redirect(url_for("student_detail", sid=u.get("sid")))
    conn = get_conn()
    students = [dict(r) for r in conn.execute(
        "SELECT * FROM students ORDER BY risk_prob DESC").fetchall()]
    courses = [dict(r) for r in conn.execute(
        "SELECT * FROM scores").fetchall()]
    warn_count = conn.execute("SELECT COUNT(*) c FROM warnings").fetchone()["c"]
    pending = conn.execute(
        "SELECT COUNT(*) c FROM warnings WHERE status='待处理'").fetchone()["c"]
    conn.close()

    level_counts = {lv: sum(1 for s in students if s["risk_level"] == lv) for lv in LEVELS}
    donut_colors = {"高风险": "#a64a42", "中风险": "#a87527",
                    "低风险": "#3d6b94", "正常": "#3c7761"}
    donut = [(lv, level_counts[lv], donut_colors[lv]) for lv in LEVELS if level_counts[lv]]

    course_stats = {}
    for c in courses:
        d = course_stats.setdefault(c["course_name"], {"n": 0, "fail": 0, "prob": []})
        d["n"] += 1
        d["fail"] += 1 - int(c["passed"] or 0)
        if c["risk_prob"] is not None:
            d["prob"].append(c["risk_prob"])
    cs = [{"name": k, "records": v["n"], "fail_rate": v["fail"] / v["n"],
           "avg_prob": float(np.mean(v["prob"])) if v["prob"] else 0}
          for k, v in course_stats.items()]
    cs.sort(key=lambda d: -d["fail_rate"])

    metrics = load_metrics() or {}
    stats = {
        "students": len(students),
        "records": len(courses),
        "warned": warn_count,
        "pending": pending,
        "high": level_counts["高风险"],
        "mid": level_counts["中风险"],
        "fail_rate": (sum(1 - int(c["passed"] or 0) for c in courses) / len(courses))
        if courses else 0,
        "expected_fail": float(np.sum([s["expect_fail"] or 0 for s in students])),
    }
    top_students = students[:10]
    class_stats = []
    for name in sorted({s["class_name"] for s in students}):
        group = [s for s in students if s["class_name"] == name]
        class_stats.append({
            "name": name,
            "total": len(group),
            "warned": sum(1 for s in group if s["risk_level"] in ("高风险", "中风险")),
            "high": sum(1 for s in group if s["risk_level"] == "高风险"),
            "avg_prob": float(np.mean([s["risk_prob"] or 0 for s in group])),
        })
    class_stats.sort(key=lambda d: (-d["warned"], -d["avg_prob"], d["name"]))
    class_total = len(class_stats)
    class_stats = class_stats[:10]
    return render_template("dashboard.html", stats=stats,
                           donut=charts.donut_chart(donut) if donut else "",
                           bar=charts.bar_chart([c["name"] for c in cs],
                                                [round(c["fail_rate"] * 100, 1) for c in cs],
                                                color="#a64a42"),
                           course_stats=cs, top_students=top_students,
                           class_stats=class_stats, class_total=class_total,
                           metrics=metrics, level_counts=level_counts)

@app.route("/students")
@admin_required
def students():
    q = request.args.get("q", "").strip()
    klass = request.args.get("class", "")
    level = request.args.get("level", "")
    page = int(request.args.get("page", 1) or 1)

    conn = get_conn()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM students ORDER BY risk_prob DESC").fetchall()]
    classes = [r["class_name"] for r in conn.execute(
        "SELECT DISTINCT class_name FROM students ORDER BY class_name").fetchall()]
    conn.close()

    if q:
        rows = [r for r in rows if q in r["student_id"] or q in (r["name"] or "")]
    if klass:
        rows = [r for r in rows if r["class_name"] == klass]
    if level:
        rows = [r for r in rows if r["risk_level"] == level]

    page_rows, page, pages, total = paginate(rows, page)
    return render_template("students.html", rows=page_rows, page=page, pages=pages,
                           total=total, classes=classes, q=q, klass=klass, level=level)

@app.route("/student/<sid>")
@login_required
def student_detail(sid):
    u = session.get("user") or {}
    if u.get("role") == "学生" and u.get("sid") != sid:
        flash("学生账号只能查看本人数据", "error")
        return redirect(url_for("student_detail", sid=u.get("sid")))
    conn = get_conn()
    stu = conn.execute("SELECT * FROM students WHERE student_id=?", (sid,)).fetchone()
    if not stu:
        conn.close()
        flash("未找到该学生", "error")
        return redirect(url_for("students"))
    records = [dict(r) for r in conn.execute(
        "SELECT * FROM scores WHERE student_id=? ORDER BY term, course_id", (sid,)).fetchall()]
    warn = conn.execute("SELECT * FROM warnings WHERE student_id=?", (sid,)).fetchone()
    conn.close()
    stu = dict(stu)

    metrics = load_metrics() or {}
    thr = (metrics.get("thresholds") or {}).get("student", {"high": 0.77, "mid": 0.65})
    gauge = charts.risk_gauge(stu["risk_prob"] or 0, high=thr["high"], mid=thr["mid"])
    bar = charts.bar_chart([r["course_name"] for r in records],
                           [round((r["risk_prob"] or 0) * 100, 1) for r in records],
                           color="#2563eb") if records else ""
    factors = (stu["main_factors"] or "").split("；")
    return render_template("student_detail.html", stu=stu, records=records,
                           warn=dict(warn) if warn else None,
                           gauge=gauge, bar=bar, factors=factors)

@app.route("/warnings")
@admin_required
def warnings():
    status = request.args.get("status", "")
    level = request.args.get("level", "")
    page = request.args.get("page", 1, type=int)
    conn = get_conn()
    all_rows = [dict(r) for r in conn.execute(
        "SELECT w.*, s.name, s.class_name, s.avg_score, s.fail_count "
        "FROM warnings w LEFT JOIN students s ON s.student_id=w.student_id "
        "ORDER BY w.risk_prob DESC").fetchall()]
    conn.close()
    counts = {"待处理": sum(1 for r in all_rows if r["status"] == "待处理"),
              "已处理": sum(1 for r in all_rows if r["status"] == "已处理"),
              "全部": len(all_rows)}
    rows = all_rows
    if status:
        rows = [r for r in rows if r["status"] == status]
    if level:
        rows = [r for r in rows if r["risk_level"] == level]
    page_rows, page, pages, total = paginate(rows, page, per_page=15)
    return render_template("warnings.html", rows=page_rows, status=status,
                           level=level, counts=counts, total=total,
                           page=page, pages=pages)

@app.route("/warnings/<int:wid>/handle", methods=["POST"])
@admin_required
def handle_warning(wid):
    note = request.form.get("note", "").strip()
    conn = get_conn()
    conn.execute("UPDATE warnings SET status='已处理', handled_at=?, note=? WHERE id=?",
                 (datetime.now().strftime("%Y-%m-%d %H:%M"), note, wid))
    conn.commit()
    conn.close()
    flash("已标记为处理完成", "success")
    return redirect(url_for("warnings"))

@app.route("/warnings/export")
@admin_required
def export_warnings():
    status = request.args.get("status", "")
    level = request.args.get("level", "")
    conn = get_conn()
    rows = [dict(r) for r in conn.execute(
        "SELECT w.student_id, s.name, s.class_name, w.risk_level, w.risk_prob, "
        "w.risk_courses, w.main_factors, w.status, w.created_at, w.handled_at, w.note "
        "FROM warnings w LEFT JOIN students s ON s.student_id=w.student_id "
        "ORDER BY w.risk_prob DESC").fetchall()]
    conn.close()
    if status:
        rows = [r for r in rows if r["status"] == status]
    if level:
        rows = [r for r in rows if r["risk_level"] == level]
    data = [[r["student_id"], r["name"], r["class_name"], r["risk_level"],
             f"{(r['risk_prob'] or 0)*100:.1f}%", r["risk_courses"], r["main_factors"],
             r["status"], r["created_at"] or "", r["handled_at"] or "", r["note"] or ""]
            for r in rows]
    return xlsx_response(data, ["学号", "姓名", "班级", "风险等级", "风险概率",
                                "风险课程", "主要因素", "状态", "生成时间", "处理时间", "处理备注"],
                         f"预警名单_{'_'.join(x for x in (level, status) if x) or '全部'}_"
                         f"{datetime.now():%Y%m%d}.xlsx", text_cols=(0, 2))

@app.route("/train", methods=["GET", "POST"])
@admin_required
def train():
    if request.method == "POST":
        try:
            train_model.main()
            app.logger.info("模型重训完成")
            conn = get_conn()
            n = refresh_predictions(conn)
            conn.close()
            load_model()
            flash(f"模型已重新训练，预警名单同步更新（{n} 人）", "success")
        except Exception as exc:                                    
            flash(f"训练失败：{exc}", "error")
        return redirect(url_for("train"))
    metrics = load_metrics()
    ctx = {"metrics": metrics}
    if metrics:
        algo = metrics["algorithms"]
        ctx["roc"] = charts.line_chart([
            {"name": a["name"], "color": c, "points": [[p["x"], p["y"]] for p in a["roc"]]}
            for a, c in zip(algo, ["#2563eb", "#f59e0b", "#16a34a"])])
        ctx["feat"] = charts.feature_bars(
            [{"name": f["name"], "importance": abs(f["coef"])}
             for f in metrics["feature_importance"][:8]], color="#2563eb")
    return render_template("train.html", **ctx)

@app.route("/import", methods=["GET", "POST"])
@admin_required
def import_data():
    if request.method == "POST":
        file = request.files.get("file")
        if not file or not file.filename:
            flash("请选择要上传的 CSV 文件", "error")
            return redirect(url_for("import_data"))
        try:
            raw = pd.read_csv(file, encoding="utf-8-sig")
        except Exception as exc:                                    
            flash(f"文件解析失败：{exc}", "error")
            return redirect(url_for("import_data"))

        clean, report = clean_import(raw)
        if clean.empty:
            flash("没有可用数据（请检查列名是否与模板一致）", "error")
            return redirect(url_for("import_data"))

        conn = get_conn()
        before = conn.execute("SELECT COUNT(*) c FROM scores").fetchone()["c"]
        upsert_scores(conn, clean)
        rebuild_student_aggregates(conn)
        after = conn.execute("SELECT COUNT(*) c FROM scores").fetchone()["c"]
        n = refresh_predictions(conn)
        conn.commit()
        conn.close()
        report.update({"before": before, "after": after, "warned": n})
        flash(f"导入完成：新增 {after - before} 条课程记录，"
              f"当前共 {after} 条，预警 {n} 人", "success")
        return render_template("import.html", report=report, preview=clean.head(10),
                               columns=list(clean.columns))
    return render_template("import.html", report=None, preview=None, columns=None)

def clean_import(raw: pd.DataFrame):
    """导入数据的清洗：去空白、转数值、截断越界、补总评、去重。"""
    df = raw.copy()
    df.columns = [str(c).strip() for c in df.columns]
    report = {"raw": len(df), "steps": []}

    missing = [c for c in ["student_id", "course_id", "course_name"] if c not in df.columns]
    if missing:
        report["steps"].append(f"缺少必需列：{'、'.join(missing)}")
        return pd.DataFrame(), report

    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].astype(str).str.replace("\u3000", "", regex=False) \
                .str.replace("\u200b", "", regex=False).str.strip()
            df[col] = df[col].replace({"nan": np.nan, "None": np.nan, "": np.nan})
    report["steps"].append("去除首尾空格与不可见字符")

    num_cols = ["credit", "usual_score", "final_score", "total_score", "absent",
                "attendance", "absence", "homework", "online_min"]
    for col in num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    report["steps"].append("数值列强制转换，非数值置空")

    for col, lo, hi in [("attendance", 0, 16), ("absence", 0, 16), ("homework", 0, 10),
                        ("online_min", 0, 900), ("usual_score", 0, 100),
                        ("final_score", 0, 100), ("total_score", 0, 100)]:
        if col in df.columns:
            before = df[col].copy()
            df[col] = df[col].clip(lo, hi)
            changed = int((before.notna() & (before != df[col])).sum())
            if changed:
                report["steps"].append(f"{col} 越界 {changed} 条，已截断到 [{lo},{hi}]")

    if "final_score" in df.columns:
        df["absent"] = df["final_score"].isna().astype(int)
        df["final_score"] = df["final_score"].fillna(0)
        report["steps"].append("期末缺失判为缺考，记 0 分")

    if "usual_score" in df.columns:
        n = int(df["usual_score"].isna().sum())
        if n:
            df["usual_score"] = df["usual_score"].fillna(df["usual_score"].median())
            report["steps"].append(f"平时成绩缺失 {n} 条，用中位数填补")

    df["total_score"] = pd.to_numeric(df.get("total_score"), errors="coerce")
    need = df["total_score"].isna()
    if need.any():
        df.loc[need, "total_score"] = (df.loc[need, "usual_score"] * 0.3
                                       + df.loc[need, "final_score"] * 0.7).round(1)
        report["steps"].append(f"总评缺失 {int(need.sum())} 条，按 0.3×平时+0.7×期末 补齐")

    before = len(df)
    df = df.drop_duplicates(subset=["student_id", "course_id"], keep="last")
    if before != len(df):
        report["steps"].append(f"按学号+课程号去重，删除 {before - len(df)} 条重复")

    df["student_id"] = df["student_id"].astype(str)
    df["passed"] = (df["total_score"] >= 60).astype(int)
    df["at_risk"] = 1 - df["passed"]

    for col in ["name", "gender", "class_name", "term"]:
        if col not in df.columns:
            df[col] = ""

    report["kept"] = len(df)
    report["dropped"] = before - len(df)
    return df[SCORE_COLUMNS + ["passed", "at_risk"]], report

def upsert_scores(conn, df):
    cols = SCORE_COLUMNS + ["passed", "at_risk"]
    rows = [tuple(r) for r in df[cols].itertuples(index=False)]
    conn.executemany(
        "INSERT INTO scores(student_id,course_id,course_name,term,credit,usual_score,"
        "final_score,total_score,absent,attendance,absence,homework,online_min,"
        "gender,class_name,name,passed,at_risk) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
        "ON DUPLICATE KEY UPDATE "
        "course_name=VALUES(course_name), term=VALUES(term), credit=VALUES(credit), "
        "usual_score=VALUES(usual_score), final_score=VALUES(final_score), "
        "total_score=VALUES(total_score), absent=VALUES(absent), "
        "attendance=VALUES(attendance), absence=VALUES(absence), "
        "homework=VALUES(homework), online_min=VALUES(online_min), "
        "gender=VALUES(gender), class_name=VALUES(class_name), name=VALUES(name), "
        "passed=VALUES(passed), at_risk=VALUES(at_risk)", rows)

def rebuild_student_aggregates(conn):
    """按课程明细重算学生级统计（人数、平均分、挂科数等）。"""
    df = pd.DataFrame(conn.execute("SELECT * FROM scores").fetchall())
    if df.empty:
        return
    agg = df.groupby("student_id").agg(
        course_count=("course_id", "nunique"),
        avg_score=("total_score", "mean"),
        min_score=("total_score", "min"),
        fail_count=("at_risk", "sum"),
        absent_count=("absent", "sum"),
        avg_attendance=("attendance", "mean"),
        total_online_min=("online_min", "sum"),
        name=("name", "first"),
        gender=("gender", "first"),
        class_name=("class_name", "first"),
    ).reset_index()
    agg["avg_score"] = agg["avg_score"].round(2)
    agg["min_score"] = agg["min_score"].round(2)
    agg["avg_attendance"] = agg["avg_attendance"].round(2)
    agg["total_online_min"] = agg["total_online_min"].round(1)
    agg["risk_label"] = ((agg["fail_count"] >= 2) | (agg["avg_score"] < 62)).astype(int)
    for r in agg.itertuples(index=False):
        conn.execute(
            "INSERT INTO students(student_id,name,gender,class_name,major,grade,"
            "course_count,avg_score,min_score,fail_count,absent_count,avg_attendance,"
            "total_online_min,risk_label) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON DUPLICATE KEY UPDATE name=VALUES(name), "
            "gender=VALUES(gender), class_name=VALUES(class_name), "
            "course_count=VALUES(course_count), avg_score=VALUES(avg_score), "
            "min_score=VALUES(min_score), fail_count=VALUES(fail_count), "
            "absent_count=VALUES(absent_count), avg_attendance=VALUES(avg_attendance), "
            "total_online_min=VALUES(total_online_min), risk_label=VALUES(risk_label)",
            (r.student_id, r.name, r.gender, r.class_name, "大数据技术", "2024级",
             int(r.course_count), r.avg_score, r.min_score, int(r.fail_count),
             int(r.absent_count), r.avg_attendance, r.total_online_min, int(r.risk_label)))

@app.route("/download/template")
@admin_required
def download_template():
    conn = get_conn()
    row = conn.execute("SELECT * FROM scores LIMIT 1").fetchone()
    conn.close()
    header = SCORE_COLUMNS
    sample = []
    if row:
        sample = [[row[c] if c in row.keys() else "" for c in header]]
    return csv_response(sample, header, "导入模板.csv")

@app.route("/api/health")
def health():
    return {"status": "ok", "time": datetime.now().isoformat(timespec="seconds")}

@app.template_filter("pct")
def pct(v, digits=1):
    try:
        return f"{float(v) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return "-"

@app.template_filter("prob")
def prob(v, digits=1):
    try:
        return f"{float(v) * 100:.{digits}f}%"
    except (TypeError, ValueError):
        return "-"

def _lan_urls(port):
    """列出本机在局域网中的可访问地址，找不到就返回空列表。"""
    import socket
    ips = set()
    try:
        sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sk.connect(("8.8.8.8", 80))
        ips.add(sk.getsockname()[0])
        sk.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return [f"http://{ip}:{port}" for ip in sorted(ips) if not ip.startswith("127.")]

if __name__ == "__main__":
    import os
    init_db()
    HOST = os.environ.get("WARN_HOST", "127.0.0.1")
    PORT = int(os.environ.get("WARN_PORT", "5000"))
    print("=" * 56)
    print("  学生成绩预警系统（分析端）")
    print(f"  本机地址：http://127.0.0.1:{PORT}")
    print(f"  管理员：{ADMIN_ID} / {LOGIN_PASSWORD}（看全部）")
    print(f"  学生　：本人学号 / {LOGIN_PASSWORD}（只看自己）")
    if HOST in ("0.0.0.0", ""):
        print("  局域网地址（同一 Wi-Fi 下其他电脑用）：")
        for u in _lan_urls(PORT):
            print("    " + u)
        print("  打不开时检查防火墙是否放行 TCP %d" % PORT)
    print("=" * 56)
    app.run(host=HOST, port=PORT, debug=False)
