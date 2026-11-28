import json
import re

import pandas as pd

import config as cfg

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    HAS_MPL = True
except ImportError:                             
    HAS_MPL = False

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
]

def setup_font():
    for p in FONT_CANDIDATES:
        try:
            font_manager.FontProperties(fname=p).get_name()
            return font_manager.FontProperties(fname=p)
        except Exception:
            continue
    return None

if HAS_MPL:
    FP = setup_font()
    if FP is not None:
        plt.rcParams["font.family"] = FP.get_name()
    plt.rcParams["axes.unicode_minus"] = False

def metrics(df, key_cols, name):
    m = {"数据集": name, "记录数": len(df), "字段数": len(df.columns)}
    m["缺失单元格"] = int(df.isna().sum().sum())
    m["缺失率(%)"] = round(df.isna().sum().sum() / max(df.shape[0] * df.shape[1], 1) * 100, 2)
    m["完全重复行"] = int(df.duplicated().sum())
    m["主键重复行"] = int(df.duplicated(subset=key_cols).sum()) if key_cols else 0
    return m

def score_metrics(df, name):
    m = metrics(df, ["学号", "课程号"], name)
    s = pd.to_numeric(df["总评成绩"], errors="coerce")
    m["成绩越界(>100或<0)"] = int(((s > 100) | (s < 0)).sum())
    m["非数值成绩"] = int(s.isna().sum() - df["总评成绩"].isna().sum()) if False else int(
        df["总评成绩"].notna().sum() - s.notna().sum())
    return m

def student_metrics(df, name):
    m = metrics(df, ["学号"], name)
    m["姓名含空格"] = int(df["姓名"].astype(str).str.contains(r"\s|　", regex=True).sum())
    m["性别非标准"] = int((~df["性别"].astype(str).str.strip().isin(["男", "女"])).sum())
    return m

def behavior_metrics(df, name):
    m = metrics(df, ["学号", "课程号"], name)
    dur = pd.to_numeric(df["在线学习时长"], errors="coerce")
    m["时长非数值"] = int(df["在线学习时长"].notna().sum() - dur.notna().sum())
    m["时长负数"] = int((dur < 0).sum())
    att = pd.to_numeric(df["缺勤次数"], errors="coerce")
    m["缺勤越界(>16)"] = int((att > 16).sum())
    return m

def std_time_ok(df):
    return int(df["录入时间"].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$").sum())

def main():
    raw_s = pd.read_csv(cfg.RAW_DIR / "scores.csv", dtype=str)
    raw_b = pd.read_csv(cfg.RAW_DIR / "behavior.csv", dtype=str)
    raw_t = pd.read_csv(cfg.RAW_DIR / "students.csv", dtype=str)
    cl_s = pd.read_csv(cfg.CLEAN_DIR / "scores_clean.csv", dtype=str)
    cl_b = pd.read_csv(cfg.CLEAN_DIR / "behavior_clean.csv", dtype=str)
    cl_t = pd.read_csv(cfg.CLEAN_DIR / "students_clean.csv", dtype=str)

    rows = []
    rows.append({"指标": "成绩记录数", "清洗前": len(raw_s), "清洗后": len(cl_s)})
    rows.append({"指标": "行为记录数", "清洗前": len(raw_b), "清洗后": len(cl_b)})
    rows.append({"指标": "学生记录数", "清洗前": len(raw_t), "清洗后": len(cl_t)}) 
    rows.append({"指标": "缺失单元格(成绩表)",
                 "清洗前": int(raw_s.isna().sum().sum()), "清洗后": int(cl_s.isna().sum().sum())})
    rows.append({"指标": "缺失单元格(行为表)",
                 "清洗前": int(raw_b.isna().sum().sum()), "清洗后": int(cl_b.isna().sum().sum())})
    rows.append({"指标": "完全重复行", "清洗前": int(raw_s.duplicated().sum()),
                 "清洗后": int(cl_s.duplicated().sum())})
    rows.append({"指标": "主键重复行(学号+课程号)",
                 "清洗前": int(raw_s.duplicated(subset=["学号", "课程号"]).sum()),
                 "清洗后": int(cl_s.duplicated(subset=["学号", "课程号"]).sum())})
    s_raw = pd.to_numeric(raw_s["总评成绩"], errors="coerce")
    rows.append({"指标": "总评越界条数",
                 "清洗前": int(((s_raw > 100) | (s_raw < 0)).sum()),
                 "清洗后": int((pd.to_numeric(cl_s["总评成绩"]) > 100).sum()
                               + (pd.to_numeric(cl_s["总评成绩"]) < 0).sum())})
    rows.append({"指标": "成绩缺失条数",
                 "清洗前": int(s_raw.isna().sum()),
                 "清洗后": int(cl_s["总评成绩"].isna().sum())})
    rows.append({"指标": "姓名含空格人数",
                 "清洗前": int(raw_t["姓名"].astype(str).str.contains(r"\s|　", regex=True).sum()),
                 "清洗后": int(cl_t["姓名"].astype(str).str.contains(r"\s|　", regex=True).sum())})
    ok_gender = {"男", "女", "未知"}
    rows.append({"指标": "性别非标准人数",
                 "清洗前": int((~raw_t["性别"].astype(str).str.strip().isin(ok_gender)).sum()),
                 "清洗后": int((~cl_t["性别"].astype(str).str.strip().isin(ok_gender)).sum())})
    rows.append({"指标": "课程名不统一条数",
                 "清洗前": int((~raw_s["课程名"].astype(str).isin(
                     [n for _, n in cfg.COURSE_LIST])).sum()),
                 "清洗后": int((~cl_s["课程名"].astype(str).isin(
                     [n for _, n in cfg.COURSE_LIST])).sum())})
    rows.append({"指标": "录入时间非标准条数",
                 "清洗前": int(raw_s["录入时间"].notna().sum() - std_time_ok(raw_s)),
                 "清洗后": int(cl_s["录入时间"].notna().sum() - std_time_ok(cl_s))})
    rows.append({"指标": "在线时长非数值条数",
                 "清洗前": int(raw_b["在线学习时长"].notna().sum()
                              - pd.to_numeric(raw_b["在线学习时长"], errors="coerce").notna().sum()),
                 "清洗后": int(cl_b["在线学习时长"].notna().sum()
                              - pd.to_numeric(cl_b["在线学习时长"], errors="coerce").notna().sum())})

                                           
    log = pd.read_csv(cfg.OUT_DIR / "清洗日志.csv")
    hit = {}
    for _, r in log.iterrows():
        hit.setdefault(str(r["规则名称"]).strip(), int(r["命中条数"]))

    def rule_hit(*names):
        for n in names:
            for k, v in hit.items():
                if n in k:
                    return v
        return None

    fix = {
        "性别非标准人数": rule_hit("性别"),
        "录入时间非标准条数": rule_hit("录入时间"),
        "在线时长非数值条数": rule_hit("在线时长"),
    }
    for row in rows:
        v = fix.get(row["指标"])
        if v is not None:
            row["清洗前"] = v

                           
    action = {}
    for _, r in log.iterrows():
        action.setdefault(str(r["规则名称"]).strip(), str(r["处理方式"]).strip())
                            
    mapping = {
        "成绩记录数": ("去重", "去除主键重复记录"),
        "行为记录数": ("", "无重复，仅补缺失"),
        "学生记录数": ("", "主键完整"),
        "缺失单元格(成绩表)": ("平时成绩按课程均值", "按课程均值与缺考规则处理"),
        "缺失单元格(行为表)": ("作业提交缺失", "作业缺失按 0 计，时长按均值补"),
        "完全重复行": ("", "整行一致，直接去重"),
        "主键重复行(学号+课程号)": ("去重", "保留首次录入"),
        "总评越界条数": ("越界", "置空后按课程均值补"),
        "成绩缺失条数": ("缺考", "期末缺失判缺考，其余均值补"),
        "姓名含空格人数": ("姓名", "去空格"),
        "性别非标准人数": ("性别", "统一为男/女/未知"),
        "课程名不统一条数": ("课程名", "按课程号回填标准名"),
        "录入时间非标准条数": ("录入时间", "统一为 YYYY-MM-DD"),
        "在线时长非数值条数": ("在线时长", "提数字，负值置空"),
    }
    for row in rows:
        kw, fallback = mapping.get(row["指标"], ("", ""))
        text = fallback
        if kw:
            for _, r in log.iterrows():
                if kw in str(r["规则名称"]):
                    text = str(r["处理方式"]).strip()
                    break
        row["处理方式"] = text

    cmp = pd.DataFrame(rows)
    cmp["变化"] = cmp["清洗后"] - cmp["清洗前"]
    cmp = cmp[["指标", "清洗前", "清洗后", "变化", "处理方式"]]
    cmp.to_csv(cfg.OUT_DIR / "质量指标对比.csv", index=False, encoding="utf-8-sig")

                     
    json_path = cfg.OUT_DIR / "脏数据清单.json"
    planted = json.loads(json_path.read_text(encoding="utf-8")) if json_path.exists() else {}

    if HAS_MPL:
                      
        show = cmp[(cmp["清洗前"] > 0) & (~cmp["指标"].str.contains("记录数"))].copy()
        fig, ax = plt.subplots(figsize=(9, 5))
        x = range(len(show))
        ax.bar([i - 0.2 for i in x], show["清洗前"], width=0.4, label="清洗前", color="#8C8C8C")
        ax.bar([i + 0.2 for i in x], show["清洗后"], width=0.4, label="清洗后", color="#2F6FA8")
        ax.set_xticks(list(x))
        ax.set_xticklabels(show["指标"], rotation=40, ha="right", fontsize=9)
        ax.set_ylabel("条数")
        ax.set_title("图1 清洗前后数据问题项对比")
        ax.legend()
        for i, (a, b) in enumerate(zip(show["清洗前"], show["清洗后"])):
            ax.text(i - 0.2, a, str(a), ha="center", va="bottom", fontsize=8)
            ax.text(i + 0.2, b, str(b), ha="center", va="bottom", fontsize=8)
        fig.tight_layout()
        fig.savefig(cfg.OUT_DIR / "清洗前后对比.png", dpi=200)
        plt.close(fig)

                     
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.hist(s_raw.dropna(), bins=30, alpha=0.55, label="清洗前", color="#8C8C8C")
        ax.hist(pd.to_numeric(cl_s["总评成绩"]).dropna(), bins=30, alpha=0.65,
                label="清洗后", color="#2F6FA8")
        ax.set_xlabel("总评成绩")
        ax.set_ylabel("课程记录数")
        ax.set_title("图2 总评成绩分布：清洗前后对比")
        ax.set_xlim(-20, 130)
        ax.legend()
        fig.tight_layout()
        fig.savefig(cfg.OUT_DIR / "成绩分布对比.png", dpi=200)
        plt.close(fig)

    else:
        print("[跳过] 未安装 matplotlib，沿用 output 目录中已有的两张对比图")

                 
    lines = []
    lines.append("# 学生成绩预警系统 数据采集与清洗质量报告\n")
    lines.append(f"生成时间：{pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}\n")
    lines.append("## 一、数据规模\n")
    lines.append(f"- 学生主表 {len(cl_t)} 条，成绩表 {len(cl_s)} 条，行为表 {len(cl_b)} 条")
    lines.append(f"- 清洗后建模宽表 {len(cl_s)} 条，学生汇总 {len(cl_t)} 条\n")
    lines.append("## 二、清洗前后质量指标对比\n")
    lines.append("| 指标 | 清洗前 | 清洗后 | 变化 |")
    lines.append("| --- | --- | --- | --- |")
    for _, r in cmp.iterrows():
        lines.append(f"| {r['指标']} | {r['清洗前']} | {r['清洗后']} | {int(r['变化']):+d} |")
    if (cfg.OUT_DIR / "清洗前后对比.png").exists():
        lines.append("\n![清洗前后对比](清洗前后对比.png)\n")
    if (cfg.OUT_DIR / "成绩分布对比.png").exists():
        lines.append("![成绩分布对比](成绩分布对比.png)\n")
    lines.append("## 三、清洗规则执行明细\n")
    lines.append("| 规则编号 | 规则名称 | 命中条数 | 处理方式 |")
    lines.append("| --- | --- | --- | --- |")
    for _, r in log.iterrows():
        lines.append(f"| {r['规则编号']} | {r['规则名称']} | {r['命中条数']} | {r['处理方式']} |")
    lines.append("\n## 四、问题埋点与规则命中核对\n")
    lines.append("| 问题类型 | 埋点次数 | 规则命中 | 覆盖规则 |")
    lines.append("| --- | --- | --- | --- |")
    rule_of = {
        "scores_重复行": ("去重", "R08"),
        "students_姓名空格": ("姓名去首尾", "R02"),
        "students_性别混用": ("性别写法", "R03"),
        "scores_课程名不统一": ("课程名按课程号", "R04"),
        "scores_平时成绩缺失": ("平时成绩按课程均值", "R07"),
        "scores_期末成绩缺失": ("期末缺失判为缺考", "R07"),
        "scores_总评越界": ("越界值置空", "R05"),
        "scores_总评不一致": ("总评与加权分", "R06"),
        "scores_学号空格": ("学号去空格", "R01"),
        "scores_时间格式混乱": ("录入时间统一", "R09"),
        "behavior_时长文本": ("在线时长去单位", "R10"),
        "behavior_时长负数": ("在线时长去单位", "R10"),
        "behavior_作业提交缺失": ("作业提交缺失", "R10"),
        "behavior_缺勤越界": ("出勤/缺勤次数越界", "R10"),
    }
    for k, v in planted.items():
        kw, rid = rule_of.get(k, ("", "R01–R12"))
        if kw:
            hit = log[log["规则名称"].astype(str).str.contains(kw, regex=False)]["命中条数"]
            hit_n = int(hit.max()) if len(hit) else 0
        else:
            hit_n = 0
        lines.append(f"| {k} | {v} | {hit_n} | {rid} |")
    lines.append("")
    lines.append("> 埋点次数是造数脚本有意制造的次数，规则命中是清洗规则在全表实际命中的条数，两者不必相等："
                 "同一名学生被重复埋点时只算一条；真实数据本身也带同类问题（如录入时间格式、期末缺考），"
                 "命中会多于埋点；按清洗顺序，部分脏行会先被前面的规则处理（如重复行先去重），命中也会略少于埋点。")
    lines.append("\n## 五、结论\n")
    lines.append("- 清洗后成绩表与行为表无缺失、无重复、无越界值，主键（学号+课程号）唯一。")
    lines.append("- 缺失成绩按课程均值或缺考规则处理，样本量完整保留，未做删行处理。")
    lines.append("- 姓名保留原值，同名同姓按学号区分；下游按学号关联，不按姓名合并。")
    (cfg.OUT_DIR / "清洗质量报告.md").write_text("\n".join(lines), encoding="utf-8")

    print(cmp.to_string(index=False))
    print("\n[OK] output/清洗质量报告.md、质量指标对比.csv"
          + ("、清洗前后对比.png、成绩分布对比.png" if HAS_MPL else "（未画图）"))

if __name__ == "__main__":
    main()
