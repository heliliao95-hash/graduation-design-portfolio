import json
import re

import pandas as pd

import config as cfg
from xlsx_writer import write_xlsx

LOG = []

def rec(rule, name, hit, action):
    LOG.append({"规则编号": rule, "规则名称": name, "命中条数": int(hit), "处理方式": action})

def txt(s):
    if pd.isna(s):
        return ""
    return str(s).replace("\u3000", " ").strip().strip("\ufeff")

                                 
def r01_student_id(df):
    before = df["学号"].astype(str)
    df["学号"] = df["学号"].map(lambda s: txt(s).replace(" ", ""))
    df["学号"] = df["学号"].map(lambda s: s.zfill(12) if s.isdigit() else s)
    hit = (before != df["学号"]).sum()
    rec("R01", "学号去空格并补齐 12 位", hit, "去空白字符 + zfill(12)，统一为主键")
    return df

                                 
def r02_name(df):
    before = df["姓名"].astype(str)
    df["姓名"] = df["姓名"].map(lambda s: txt(s).replace(" ", ""))
    hit = (before != df["姓名"]).sum()
    rec("R02", "姓名去首尾及中间空格", hit, "strip + 去除全角空格，避免同一人多种写法")
    return df

                                 
def r03_gender(df):
    mapping = {"男": "男", "m": "男", "M": "男", "女": "女", "f": "女", "F": "女"}
    before = df["性别"].astype(str)
    df["性别"] = df["性别"].map(lambda s: mapping.get(txt(s), txt(s)))
    df["性别"] = df["性别"].map(lambda s: s if s in ("男", "女") else "未知")
    hit = (before != df["性别"]).sum()
    rec("R03", "性别写法统一为男/女/未知", hit,
        "M/m→男，F/f→女，空值→未知，符合 GB/T 2261.1 编码习惯")
    return df

                                  
def r04_course(df):
    std = {c: n for c, n in cfg.COURSE_LIST}
    alias = {"高数": "C001", "高等数学(上)": "C001", "大学英语(1)": "C002", "大英": "C002"}
    before = df["课程名"].astype(str)
    df["课程名"] = [
        std.get(cno, alias.get(txt(nm), txt(nm))) for cno, nm in zip(df["课程号"], df["课程名"])
    ]
    hit = (before != df["课程名"]).sum()
    rec("R04", "课程名按课程号回填标准名称", hit,
        "建课程字典 + 别名映射（高数→高等数学、大学英语(1)→大学英语）")
    return df

                                        
def r08_dedup(df):
    before = len(df)
    df = df.drop_duplicates(subset=["学号", "课程号"], keep="first").reset_index(drop=True)
    rec("R08", "按（学号，课程号）去重", before - len(df), "保留首次录入记录，重复录入丢弃")
    return df

                                        
def r05_numeric(df):
    hit = 0
    for c in ["平时成绩", "期末成绩", "总评成绩"]:
        raw = df[c].copy()
        df[c] = pd.to_numeric(df[c], errors="coerce")
        hit += (raw.notna() & df[c].isna()).sum()
        out = (df[c] < cfg.PASS_SCORE_MIN) | (df[c] > cfg.PASS_SCORE_MAX)
        hit += out.sum()
        df.loc[out, c] = None
    rec("R05", "成绩转数值并将越界值置空", hit, "非数值转 NaN；不在 [0,100] 的值判为录入错误，置空待补")
    return df

                                   
def r06_consistency(df):
    mask = df[["平时成绩", "期末成绩", "总评成绩"]].notna().all(axis=1)
    calc = (df["平时成绩"] * 0.3 + df["期末成绩"] * 0.7).round(1)
    diff = (df["总评成绩"] - calc).abs()
    bad = mask & (diff > cfg.INCONSISTENT_GAP)
    df.loc[bad, "总评成绩"] = calc[bad]
    rec("R06", f"总评与加权分差值>{cfg.INCONSISTENT_GAP} 分则按公式重算", bad.sum(),
        "总评=平时×0.3+期末×0.7，超阈值视为录入错误，用公式值覆盖")
    return df

                                 
def r07_missing(df):
                      
    n_u = df["平时成绩"].isna().sum()
    df["平时成绩"] = df.groupby("课程号")["平时成绩"].transform(lambda s: s.fillna(round(s.mean(), 1)))
                                 
    df["缺考"] = df["期末成绩"].isna().astype(int)
    n_f = int(df["缺考"].sum())
    df["期末成绩"] = df["期末成绩"].fillna(0)
    df["总评成绩"] = (df["平时成绩"] * 0.3 + df["期末成绩"] * 0.7).round(1)
    n_t = int(df["总评成绩"].isna().sum())
    df["总评成绩"] = df["总评成绩"].fillna(df.groupby("课程号")["总评成绩"].transform("mean").round(1))
    rec("R07", "平时成绩按课程均值填补", n_u, "不删行，用同课程均值，避免样本损失")
    rec("R07", "期末缺失判为缺考（记 0 分）", n_f, "新增缺考标记列，总评按 0.3×平时 重算，保留缺考信息")
    rec("R07", "总评仍缺失时按课程均值兜底", n_t, "兜底规则，保证下游无空值")
    return df

                                   
def r09_datetime(df):
    def parse(s):
        s = txt(s)
        if not s:
            return None
        s = s.replace("年", "-").replace("月", "-").replace("日", "")
        s = s.split(" ")[0].replace("/", "-")
        parts = [p for p in re.split(r"-", s) if p]
        if len(parts) >= 3:
            y, m, d = parts[0], parts[1].zfill(2), parts[2].zfill(2)
            return f"{y}-{m}-{d}"
        return None

    before = df["录入时间"].astype(str)
    df["录入时间"] = df["录入时间"].map(parse)
    hit = (before != df["录入时间"]).sum()
    rec("R09", "录入时间统一为 YYYY-MM-DD", hit, "兼容 2026/1/15、2026年1月15日、带时分三种写法")
    return df

                                  
def r10_behavior(df):
    for c in ["出勤次数", "缺勤次数", "作业提交次数"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["在线学习时长"] = df["在线学习时长"].map(
        lambda v: float(re.sub(r"[^\d.\-]", "", str(v)) or 0) if pd.notna(v) else None)
    neg = (df["在线学习时长"] < 0).sum()
    df.loc[df["在线学习时长"] < 0, "在线学习时长"] = None
    n_u = df["在线学习时长"].isna().sum()
    df["在线学习时长"] = df["在线学习时长"].fillna(
        df.groupby("课程号")["在线学习时长"].transform("mean").round(0))

                                       
    over = (df["缺勤次数"] > 16) | (df["出勤次数"] < 0)
    df.loc[df["缺勤次数"] > 16, "缺勤次数"] = 16
    df["出勤次数"] = (16 - df["缺勤次数"]).clip(lower=0)
    df.loc[over, "出勤次数"] = 0

    n_h = df["作业提交次数"].isna().sum()
    df["作业提交次数"] = df["作业提交次数"].fillna(0)

    rec("R10", "在线时长去单位并处理负值", int(neg + n_u),
        "正则提取数字；“45分钟”→45，负值置空后按课程均值补")
    rec("R10", "出勤/缺勤次数越界修正", int(over.sum()), "缺勤>16 判为录入错误，出勤=16-缺勤 重算")
    rec("R10", "作业提交缺失按 0 计", int(n_h), "缺失即未提交，填 0 并保留")
    return df

                                
def r11_foreign(scores, behavior, students):
    ok = set(students["学号"])
    n_s = (~scores["学号"].isin(ok)).sum()
    n_b = (~behavior["学号"].isin(ok)).sum()
    scores = scores[scores["学号"].isin(ok)].reset_index(drop=True)
    behavior = behavior[behavior["学号"].isin(ok)].reset_index(drop=True)
    rec("R11", "学号外键校验", int(n_s + n_b), "主表不存在的学号记录剔除，保证关联完整")
    return scores, behavior

                                
def r12_same_name(df):
    df["姓名"] = df["姓名"].fillna("").astype(str).str.replace(r"\s+", "", regex=True)
    dup = df.groupby(["班级", "姓名"]).size()
    dup = dup[dup > 1]
    rec("R12", "同名同姓核对", int(dup.sum()),
        f"同班同名 {len(dup)} 组、{int(dup.sum())} 人，按学号区分不合并")
    return df

def export_xlsx(df, stem, text_names):
    cols = list(df.columns)
    text_idx = [cols.index(c) for c in text_names if c in cols]
    rows = []
    for rec in df.itertuples(index=False, name=None):
        row = []
        for v in rec:
            if v is None or (isinstance(v, float) and v != v):
                row.append(None)
            elif hasattr(v, "item"):
                row.append(v.item())
            else:
                row.append(v)
        rows.append(row)
    num_fmt = {
        i: "0.0" for i, c in enumerate(cols)
        if any(k in str(c) for k in ("成绩", "平均分", "时长", "概率", "均值"))
    }
    cfg.XLSX_DIR.mkdir(parents=True, exist_ok=True)
    write_xlsx(cfg.XLSX_DIR / f"{stem}.xlsx", stem, cols, rows,
               text_cols=text_idx, num_formats=num_fmt)

def main():
    cfg.CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    cfg.OUT_DIR.mkdir(parents=True, exist_ok=True)

    students = pd.read_csv(cfg.RAW_DIR / "students.csv", dtype=str)
    scores = pd.read_csv(cfg.RAW_DIR / "scores.csv", dtype=str)
    behavior = pd.read_csv(cfg.RAW_DIR / "behavior.csv", dtype=str)
    print(f"读入原始：students {len(students)}、scores {len(scores)}、behavior {len(behavior)}")

         
    students = r03_gender(r02_name(r01_student_id(students)))
    students = r12_same_name(students)
    students = students.drop_duplicates(subset=["学号"], keep="first").reset_index(drop=True)

                                       
    scores = r01_student_id(scores)
    scores = r04_course(scores)
    scores = r08_dedup(scores)
    scores = r05_numeric(scores)
    scores = r06_consistency(scores)
    scores = r07_missing(scores)
    scores = r09_datetime(scores)

         
    behavior = r01_student_id(behavior)
    behavior = r10_behavior(behavior)
    behavior = r08_dedup(behavior)

    scores, behavior = r11_foreign(scores, behavior, students)

           
    students.to_csv(cfg.CLEAN_DIR / "students_clean.csv", index=False, encoding="utf-8-sig")
    scores.to_csv(cfg.CLEAN_DIR / "scores_clean.csv", index=False, encoding="utf-8-sig")
    behavior.to_csv(cfg.CLEAN_DIR / "behavior_clean.csv", index=False, encoding="utf-8-sig")

                         
    wide = scores.merge(behavior.drop(columns=["采集时间"], errors="ignore"),
                        on=["学号", "课程号"], how="left")
    wide = wide.merge(students[["学号", "姓名", "性别", "班级"]], on="学号", how="left")
    wide["是否及格"] = (wide["总评成绩"] >= 60).astype(int)
    wide.to_csv(cfg.CLEAN_DIR / "model_dataset.csv", index=False, encoding="utf-8-sig")

                     
    summary = wide.groupby(["学号", "姓名", "班级"], as_index=False).agg(
        课程数=("课程号", "count"),
        平均分=("总评成绩", "mean"),
        最低分=("总评成绩", "min"),
        挂科数=("是否及格", lambda s: int((s == 0).sum())),
        缺考次数=("缺考", "sum"),
        平均出勤=("出勤次数", "mean"),
        在线时长合计=("在线学习时长", "sum"),
    ).round(1)
    summary["预警标签"] = ((summary["挂科数"] >= 2) | (summary["平均分"] < 62)).astype(int)
    summary.to_csv(cfg.CLEAN_DIR / "student_summary.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame(LOG).to_csv(cfg.OUT_DIR / "清洗日志.csv", index=False, encoding="utf-8-sig")

                                                 
    export_xlsx(students, "students_clean", ("学号",))
    export_xlsx(scores, "scores_clean", ("学号", "课程号"))
    export_xlsx(behavior, "behavior_clean", ("学号", "课程号"))
    export_xlsx(wide, "model_dataset", ("学号", "课程号"))
    export_xlsx(summary, "student_summary", ("学号",))

    print(pd.DataFrame(LOG).to_string(index=False))
    print(f"\n清洗后：成绩 {len(scores)} 行、行为 {len(behavior)} 行、宽表 {len(wide)} 行、学生汇总 {len(summary)} 行")
    print(f"预警学生数：{int(summary['预警标签'].sum())} / {len(summary)}")

if __name__ == "__main__":
    main()
