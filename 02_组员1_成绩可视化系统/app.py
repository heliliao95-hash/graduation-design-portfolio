import os
from collections import Counter, OrderedDict

import pandas as pd
from flask import (Flask, flash, redirect, render_template, request,
                   session, url_for)

from services import charts_viz as cv

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")

app = Flask(__name__)
app.secret_key = "warning-viz-2024"

                                            
USERS = {
    "202414730127": ("000000", "管理员"),
    "123456": ("123456", "访客"),
}

def login_required(view):
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper

def admin_required(view):
    def wrapper(*args, **kwargs):
        u = session.get("user")
        if not u:
            return redirect(url_for("login"))
        if u.get("role") != "管理员":
            flash("该页面需要管理员账号", "error")
            return redirect(url_for("overview"))
        return view(*args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper

@app.context_processor
def inject_user():
    return {"user": session.get("user")}

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        row = USERS.get(username)
        if row and row[0] == password:
            session["user"] = {"username": username, "role": row[1],
                               "name": "管理员" if row[1] == "管理员" else "访客"}
            return redirect(url_for("overview"))
        flash("账号或密码错误", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))
app.jinja_env.globals["PALETTE"] = cv.PALETTE

LEVELS = ["高风险", "中风险", "低风险", "正常"]
LEVEL_COLOR = {"高风险": "#a64a42", "中风险": "#a87527",
               "低风险": "#3d6b94", "正常": "#3c7761"}
TERMS = ["2025-2026-1", "2025-2026-2", "2026-2027-1"]
TERM_CN = {"2025-2026-1": "第一学期", "2025-2026-2": "第二学期",
           "2026-2027-1": "第三学期"}
BEHAVIOR_CN = {"attendance": "出勤次数", "homework": "作业提交次数",
               "online_min": "在线学习时长", "absence": "缺勤次数"}

def load():
    scores = pd.read_csv(os.path.join(DATA, "scores.csv"), encoding="utf-8-sig",
                         dtype={"student_id": str})
    stu = pd.read_csv(os.path.join(DATA, "students_viz.csv"), encoding="utf-8-sig",
                      dtype={"student_id": str})
    for c in ("attendance", "absence", "homework", "online_min", "total_score", "credit"):
        scores[c] = pd.to_numeric(scores[c], errors="coerce")
    for c in ("avg_score", "min_score", "fail_count", "absent_count",
              "avg_attendance", "total_online_min", "risk_prob", "expect_fail"):
        if c in stu:
            stu[c] = pd.to_numeric(stu[c], errors="coerce")
    return scores, stu

SCORES, STU = load()
CLASSES = sorted(SCORES["class_name"].dropna().unique().tolist())
COURSES = sorted(SCORES["course_name"].dropna().unique().tolist())

def pick(name):
    v = request.args.get(name, "").strip()
    return v

def filter_scores(df):
    cls, term = pick("class"), pick("term")
    if cls:
        df = df[df["class_name"] == cls]
    if term:
        df = df[df["term"] == term]
    return df, cls, term

def corr(x, y):
    n = len(x)
    if n < 3:
        return 0.0
    mx, my = sum(x) / n, sum(y) / n
    dx = sum((a - mx) ** 2 for a in x) ** 0.5
    dy = sum((b - my) ** 2 for b in y) ** 0.5
    if not dx or not dy:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (dx * dy)

                                                                          
@app.route("/")
@login_required
def overview():
    df, cls, term = filter_scores(SCORES)
    stu = STU[STU["class_name"] == cls] if cls else STU
    total = len(df)
    fail = int((df["total_score"] < 60).sum())
    kpi = OrderedDict([
        ("学生人数", f"{df['student_id'].nunique()}"),
        ("课程记录", f"{total}"),
        ("不及格人次", f"{fail}"),
        ("不及格率", f"{fail / total * 100:.2f}%" if total else "—"),
        ("预警学生", f"{int(stu['risk_label'].sum())}"),
    ])
    hist = cv.histogram(df["total_score"].dropna().tolist(), 16,
                        "总评成绩（分）", "人次", marks=[(60, "60 分及格线")])
    boxes = [(c, df.loc[df["course_name"] == c, "total_score"].dropna().tolist())
             for c in COURSES]
    boxes = [(c, v) for c, v in boxes if v]
    box = cv.boxplot(boxes, "总评成绩")
    cnt = Counter(stu["risk_level"].fillna("正常"))
    donut = cv.donut_chart([(lv, cnt.get(lv, 0), LEVEL_COLOR[lv]) for lv in LEVELS])
    trend_series = []
    for i, t in enumerate(TERMS):
        sub = SCORES[SCORES["term"] == t]
        if cls:
            sub = sub[sub["class_name"] == cls]
        trend_series.append(round(float(sub["total_score"].mean()), 2) if len(sub) else 0)
    trend = cv.grouped_bar(["第一学期", "第二学期", "第三学期"],
                           [("平均总评", trend_series, cv.PALETTE[0])],
                           ylabel="平均分", unit=" 分")
    return render_template("overview.html", active="overview", kpi=kpi,
                           cls=cls, term=term, classes=CLASSES,
                           hist=hist, box=box, donut=donut, trend=trend,
                           subtitle="全部班级" if not cls else cls)

                                                                         
@app.route("/scores")
@login_required
def scores_page():
    df, cls, term = filter_scores(SCORES)
    boxes = [(c, df.loc[df["course_name"] == c, "total_score"].dropna().tolist())
             for c in COURSES]
    boxes = [(c, v) for c, v in boxes if v]
    boxes.sort(key=lambda x: sum(x[1]) / len(x[1]))
    box = cv.boxplot(boxes, "总评成绩")
    hist = cv.histogram(df["total_score"].dropna().tolist(), 20,
                        "总评成绩（分）", "人次", marks=[(60, "60")])

    classes = sorted(df["class_name"].dropna().unique().tolist())
    matrix, rows = [], []
    for c in classes:
        row = []
        for k in COURSES:
            sub = df[(df["class_name"] == c) & (df["course_name"] == k)]
            row.append(round(float((sub["total_score"] >= 60).mean() * 100), 1) if len(sub) else None)
        matrix.append(row)
        rows.append(c)
    heat = cv.heatmap(rows, COURSES, matrix, unit="%", fmt="{:.1f}")

    stats = []
    for c in COURSES:
        v = df.loc[df["course_name"] == c, "total_score"].dropna()
        if not len(v):
            continue
        stats.append({
            "课程": c, "选课人次": len(v), "平均分": f"{v.mean():.1f}",
            "标准差": f"{v.std():.1f}", "最高": f"{v.max():.1f}", "最低": f"{v.min():.1f}",
            "通过率": f"{(v >= 60).mean() * 100:.1f}%",
        })
    return render_template("scores.html", active="scores", box=box, hist=hist,
                           heat=heat, stats=stats, cls=cls, term=term,
                           classes=CLASSES, subtitle="全部班级" if not cls else cls)

                                                                         
@app.route("/behavior")
@login_required
def behavior_page():
    df, cls, term = filter_scores(SCORES)
    df = df.dropna(subset=["total_score"])
    sample = df.sample(min(900, len(df)), random_state=7) if len(df) > 900 else df
    sc_att = cv.scatter(list(zip(sample["attendance"], sample["total_score"])),
                        "出勤次数（次）", "总评成绩", trend=True)
    sc_hw = cv.scatter(list(zip(sample["homework"], sample["total_score"])),
                       "作业提交次数（次）", "总评成绩", color="#10b981", trend=True)

    pairs = [("attendance", "出勤次数"), ("homework", "作业提交次数"),
             ("online_min", "在线学习时长"), ("absence", "缺勤次数")]
    rs = [(name, round(corr(df[k].tolist(), df["total_score"].tolist()), 3))
          for k, name in pairs]
    rs.sort(key=lambda x: -abs(x[1]))
    corr_bar = cv.grouped_bar([n for n, _ in rs],
                              [("与总评的相关系数", [v for _, v in rs],
                                cv.PALETTE[3])], ylabel="r", unit="")

    pass_df = df[df["total_score"] >= 60]
    fail_df = df[df["total_score"] < 60]
    metrics = [("attendance", "出勤次数"), ("homework", "作业次数"),
               ("online_min", "在线时长/10", ), ("absence", "缺勤次数")]
    cats, a, b = [], [], []
    for k, name in metrics:
        scale = 10 if k == "online_min" else 1
        cats.append(name)
        a.append(round(float(pass_df[k].mean() / scale), 1))
        b.append(round(float(fail_df[k].mean() / scale), 1))
    cmp_bar = cv.grouped_bar(cats, [("及格组", a, cv.PALETTE[2]),
                                    ("不及格组", b, cv.PALETTE[4])], ylabel="均值")

    n_pass, n_fail = len(pass_df), len(fail_df)
    rows = []
    for k, name in pairs:
        rows.append({
            "指标": name,
            "及格组": f"{pass_df[k].mean():.2f}",
            "不及格组": f"{fail_df[k].mean():.2f}",
            "差值": f"{pass_df[k].mean() - fail_df[k].mean():+.2f}",
            "相关系数": f"{corr(df[k].tolist(), df['total_score'].tolist()):+.3f}",
        })
    return render_template("behavior.html", active="behavior", sc_att=sc_att,
                           sc_hw=sc_hw, corr_bar=corr_bar, cmp_bar=cmp_bar,
                           rows=rows, n_pass=n_pass, n_fail=n_fail,
                           cls=cls, term=term, classes=CLASSES,
                           subtitle="全部班级" if not cls else cls)

                                                                         
@app.route("/risk")
@login_required
def risk_page():
    cls = pick("class")
    stu = STU[STU["class_name"] == cls] if cls else STU
    cnt = Counter(stu["risk_level"].fillna("正常"))
    n_stu = len(stu)
    n_watch = sum(cnt.get(x, 0) for x in LEVELS[:3])
    n_warn = cnt.get("中风险", 0) + cnt.get("高风险", 0)
    n_high = cnt.get("高风险", 0)
    n_low = cnt.get("低风险", 0)
    n_normal = cnt.get("正常", 0)
    pct = lambda n: f"{n / n_stu * 100:.1f}%" if n_stu else "0.0%"
    funnel = cv.funnel([("全体学生", n_stu),
                        ("关注名单", n_watch),
                        ("中风险及以上", n_warn),
                        ("高风险", n_high)])

    classes = sorted(STU["class_name"].dropna().unique().tolist())
    series = []
    for lv in LEVELS:
        series.append((lv, [int(((STU["class_name"] == c) &
                                 (STU["risk_level"].fillna("正常") == lv)).sum())
                            for c in classes], LEVEL_COLOR[lv]))
    stack = cv.stacked_bar(classes, series, ylabel="人数", width=1180, height=340)

    ordered = stu.sort_values("risk_prob", ascending=False).reset_index(drop=True)
    total_warn = max(int(ordered["risk_label"].sum()), 1)
    xs, ys, hit = [], [], 0
    for i, row in ordered.iterrows():
        hit += int(row["risk_label"])
        xs.append(i + 1)
        ys.append(round(hit / total_warn * 100, 2))
    curve = cv.scatter(list(zip(xs, ys)), "按风险概率降序的学生序号",
                       "已覆盖的真实预警学生（%）", color="#ef4444", trend=False,
                       width=620, height=300)

    hist = cv.histogram(stu["risk_prob"].dropna().tolist(), 10,
                        "风险概率（0–1）", "人数", height=330,
                        xlim=(0, 1), xticks=[i / 10 for i in range(11)],
                        show_counts=True, bin_labels=True,
                        unit="人", range_unit="")

    top = ordered.head(12)[["student_id", "name", "class_name", "risk_level",
                            "risk_prob", "expect_fail", "fail_count", "avg_score"]]
    top_rows = [{
        "学号": r["student_id"], "姓名": r["name"], "班级": r["class_name"],
        "等级": r["risk_level"], "风险概率": f"{r['risk_prob'] * 100:.1f}%",
        "预计挂科": f"{r['expect_fail']:.2f}", "实际挂科": int(r["fail_count"]),
        "平均分": f"{r['avg_score']:.1f}",
    } for _, r in top.iterrows()]
    return render_template("risk.html", active="risk", funnel=funnel, stack=stack,
                           curve=curve, hist=hist, top_rows=top_rows,
                           cls=cls, classes=CLASSES,
                           subtitle="全部班级" if not cls else cls,
                           n_stu=n_stu, n_warn=n_warn, n_watch=n_watch,
                           n_high=n_high, n_low=n_low, n_normal=n_normal,
                           pct_watch=pct(n_watch), pct_warn=pct(n_warn),
                           pct_high=pct(n_high), pct_normal=pct(n_normal))

                                                                         
@app.route("/compare")
@admin_required
def compare_page():
    a_id = request.args.get("a", "").strip()
    b_id = request.args.get("b", "").strip()
    if not a_id:
        high = STU[STU["risk_level"] == "高风险"].head(1)
        low = STU[STU["risk_level"] == "正常"].head(1)
        a_id = high.iloc[0]["student_id"] if len(high) else STU.iloc[0]["student_id"]
        b_id = low.iloc[0]["student_id"] if len(low) else STU.iloc[1]["student_id"]

    def one(sid):
        s = STU[STU["student_id"] == sid]
        d = SCORES[SCORES["student_id"] == sid].sort_values("course_id")
        return (s.iloc[0] if len(s) else None), d

    sa, da = one(a_id)
    sb, db = one(b_id)
    radar = ""
    bar = ""
    if sa is not None and sb is not None and len(da) and len(db):
        axes = da["course_name"].tolist()
        radar = cv.radar(axes, [(f"{sa['name']}（{sa['student_id'][-4:]}）",
                                 da["total_score"].tolist(), cv.PALETTE[4]),
                                (f"{sb['name']}（{sb['student_id'][-4:]}）",
                                 db["total_score"].tolist(), cv.PALETTE[0])])
        bar = cv.grouped_bar(
            ["出勤次数", "作业次数", "在线时长/10", "缺勤次数"],
            [(f"{sa['name']}", [da["attendance"].mean(), da["homework"].mean(),
                                da["online_min"].mean() / 10, da["absence"].mean()],
              cv.PALETTE[4]),
             (f"{sb['name']}", [db["attendance"].mean(), db["homework"].mean(),
                                db["online_min"].mean() / 10, db["absence"].mean()],
              cv.PALETTE[0])], ylabel="均值")

    def brief(s, d):
        if s is None:
            return None
        return {"学号": s["student_id"], "姓名": s["name"], "班级": s["class_name"],
                "平均分": f"{s['avg_score']:.1f}", "最低分": f"{s['min_score']:.1f}",
                "挂科门数": int(s["fail_count"]), "预警等级": s["risk_level"],
                "风险概率": f"{s['risk_prob'] * 100:.1f}%",
                "总出勤": f"{d['attendance'].sum():.0f}",
                "总在线时长": f"{d['online_min'].sum():.0f} 分钟",
                "第二课堂学分": f"{s['credit2']:.0f}" if 'credit2' in s.index and s['credit2'] == s['credit2'] else "—",
                "二课参与时长": f"{s['minutes']:.0f} 分钟" if 'minutes' in s.index and s['minutes'] == s['minutes'] else "—"}
    detail = []
    if sa is not None and sb is not None:
        for r in da.itertuples():
            other = db[db["course_id"] == r.course_id]
            detail.append({
                "课程": r.course_name,
                f"{sa['name']}": f"{r.total_score:.1f}",
                f"{sb['name']}": f"{other.iloc[0]['total_score']:.1f}" if len(other) else "—",
                "差值": (f"{r.total_score - other.iloc[0]['total_score']:+.1f}"
                         if len(other) else "—"),
            })
    return render_template("compare.html", active="compare", radar=radar, bar=bar,
                           a=brief(sa, da), b=brief(sb, db), detail=detail,
                           students=STU.sort_values("student_id").to_dict("records"),
                           a_id=a_id, b_id=b_id, subtitle="两名学生")

@app.route("/api/health")
def health():
    return {"ok": True, "students": len(STU), "records": len(SCORES),
            "courses": len(COURSES), "classes": len(CLASSES)}

def _lan_urls(port):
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
    HOST = os.environ.get("WARN_HOST", "127.0.0.1")
    PORT = int(os.environ.get("WARN_PORT", "5001"))
    print(f"数据：{len(SCORES)} 条课程记录，{len(STU)} 名学生")
    print(f"本机地址：http://127.0.0.1:{PORT}")
    if HOST in ("0.0.0.0", ""):
        print("局域网地址（同一 Wi-Fi 下其他电脑用）：")
        for u in _lan_urls(PORT):
            print("    " + u)
        print("打不开时检查防火墙是否放行 TCP %d" % PORT)
    app.run(host=HOST, port=PORT, debug=False)
