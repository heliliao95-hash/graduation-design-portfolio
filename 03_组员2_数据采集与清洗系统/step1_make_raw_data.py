import json
import random
import sys

import pandas as pd

import config as cfg

random.seed(cfg.SEED)

SURNAME = list("赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜")
GIVEN = list("伟芳娜敏静丽强磊jun军洋勇艳杰娟涛明超秀霞平刚桂英华玉兰萍鹏辉宇鑫")

GENDER_DIRTY = ["男", "女", "M", "F", "m", "女 ", "", "男 "]

                                     
                                     
ABILITY = {}

                                   
COURSE_DIFF = {"C001": 0.9, "C002": 0.2, "C003": 0.0,
               "C004": 0.1, "C005": 0.3, "C006": 0.2}

def load_roster():
    if not cfg.ROSTER_FILE.exists():
        return None
    df = pd.read_csv(cfg.ROSTER_FILE, encoding="utf-8-sig", dtype={"学号": str})
    keep = ["学号", "姓名", "性别", "班级", "专业", "入学年份",
            "二课学分", "参与时长", "思想学分", "志愿学分"]
    for c in keep:
        if c not in df.columns:
            df[c] = None
    return df[keep].reset_index(drop=True)

def make_students(n):
    real = load_roster()
    if real is not None and len(real):
        rows = real.to_dict("records")
        print(f"      使用真实名册：{len(rows)} 人，{real['班级'].nunique()} 个班")
    else:
        rows = []
        for i in range(1, n + 1):
            sid = f"2024{i:06d}"
            name = random.choice(SURNAME) + "".join(random.choice(GIVEN) for _ in range(random.choice([1, 2])))
            gender = random.choice(["男", "女"])
            cls = f"大数据{24}30{random.choice([1, 2, 3])}"
            rows.append({
                "学号": sid,
                "姓名": name,
                "性别": gender,
                "班级": cls,
                "专业": "大数据技术",
                "入学年份": 2024,
            })
    ability_rng = random.Random(cfg.SEED + 101)
    for row in rows:
                                     
                                    
        ABILITY[row["学号"]] = ability_rng.gauss(0, 1)
    return pd.DataFrame(rows)

def make_scores(students):
    base = students.merge(
        pd.DataFrame(cfg.COURSE_LIST, columns=["课程号", "课程名"]), how="cross")
    base["学分"] = base["课程号"].map(lambda c: 4 if c in ("C001", "C002") else 2)
    base["学期"] = base["课程号"].map(
        lambda c: cfg.TERM_LIST[0] if c in ("C001", "C002") else
        cfg.TERM_LIST[1] if c in ("C003", "C004") else cfg.TERM_LIST[2])

    score_rng = random.Random(cfg.SEED + 102)

    def score_row(r):
        ability = ABILITY[r["学号"]]
        diff = COURSE_DIFF[r["课程号"]]
                              
        usual = min(100.0, max(40.0, score_rng.gauss(82 + 7 * ability - 4 * diff, 4)))
        absent = score_rng.random() < 0.02                  
                               
        final = None if absent else min(
            100.0, max(0.0, score_rng.gauss(78 + 14 * ability - 7 * diff, 9)))
        total = None if final is None else usual * 0.3 + final * 0.7
        return pd.Series({
            "平时成绩": round(usual, 1),
            "期末成绩": None if final is None else round(final, 1),
            "总评成绩": None if total is None else round(total, 1),
        })

    base[["平时成绩", "期末成绩", "总评成绩"]] = base.apply(score_row, axis=1)
    def rand_time():
        r = random.random()
        m, d = random.randint(1, 6), random.randint(1, 28)
        if r < 0.6:
            return f"2026-{m:02d}-{d:02d}"                           
        if r < 0.8:
            return f"2026/{m}/{d}"                                   
        return f"2026年{m}月{d}日"                                    

    base["录入时间"] = [rand_time() for _ in range(len(base))]
    return base[["学号", "课程号", "课程名", "学期", "平时成绩", "期末成绩", "总评成绩", "学分", "录入时间"]]

def make_behavior(students):
    benefit_rng = random.Random(cfg.SEED + 103)
    rows = []
    for _, s in students.iterrows():
        ability = ABILITY[s["学号"]]
                                             
        habit = 0.75 * ability + benefit_rng.gauss(0, 0.55)
        for cno, _name in cfg.COURSE_LIST:
            h = habit + benefit_rng.gauss(0, 0.35)
            absent = int(min(6, max(0, round(2.5 - 1.8 * h + benefit_rng.gauss(0, 1.5)))))
            rows.append({
                "学号": s["学号"],
                "课程号": cno,
                "出勤次数": 16 - absent,
                "缺勤次数": absent,
                "作业提交次数": int(min(10, max(0, round(6.5 + 1.8 * h + benefit_rng.gauss(0, 1.4))))),
                "在线学习时长": int(min(600, max(30, round(320 + 90 * h + benefit_rng.gauss(0, 90))))),
                "采集时间": "2026-06-30 23:00:00",
            })
    return pd.DataFrame(rows)

def inject_dirty(students, scores, behavior):
    planted = {}
    scores = scores.copy()

            
    dup = scores.sample(60, random_state=1)
    scores = pd.concat([scores, dup], ignore_index=True)
    planted["scores_重复行"] = len(dup)

                      
    idx = students.sample(30, random_state=2).index
    students.loc[idx, "姓名"] = students.loc[idx, "姓名"].map(lambda n: f" {n} " if random.random() < 0.5 else f"　{n}")
    planted["students_姓名空格"] = len(idx)

               
    idx = students.sample(40, random_state=3).index
    students.loc[idx, "性别"] = [random.choice(GENDER_DIRTY) for _ in idx]
    planted["students_性别混用"] = len(idx)

              
    idx = scores.sample(20, random_state=4).index
    scores.loc[idx, "课程名"] = "高数"
    idx2 = scores.sample(20, random_state=5).index
    scores.loc[idx2, "课程名"] = "大学英语(1)"
    planted["scores_课程名不统一"] = 40

               
    idx = scores.sample(50, random_state=6).index
    scores.loc[idx, "平时成绩"] = None
    planted["scores_平时成绩缺失"] = len(idx)

                   
    idx = scores.sample(40, random_state=7).index
    scores.loc[idx, "期末成绩"] = None
    planted["scores_期末成绩缺失"] = len(idx)

             
    idx = scores.sample(30, random_state=8).index
    scores.loc[idx, "总评成绩"] = [round(random.uniform(101, 120), 1) for _ in idx]
    idx = scores.sample(15, random_state=9).index
    scores.loc[idx, "总评成绩"] = [round(random.uniform(-10, -1), 1) for _ in idx]
    planted["scores_总评越界"] = 45

                               
    idx = scores.dropna(subset=["平时成绩", "期末成绩", "总评成绩"]).sample(40, random_state=10).index
    scores.loc[idx, "总评成绩"] = scores.loc[idx, "总评成绩"] + 15
    planted["scores_总评不一致"] = len(idx)

              
    idx = scores.sample(20, random_state=11).index
    scores.loc[idx, "学号"] = scores.loc[idx, "学号"].map(lambda s: f" {s}")
    planted["scores_学号空格"] = len(idx)

                  
    idx = scores.sample(120, random_state=12).index
    scores.loc[idx, "录入时间"] = [
        f"2026年{random.randint(1, 6)}月{random.randint(1, 28)}日" for _ in idx
    ]
    idx = scores.sample(80, random_state=13).index
    scores.loc[idx, "录入时间"] = [
        f"2026-0{random.randint(1, 6)}-{random.randint(10, 28)} 10:30" for _ in idx
    ]
    planted["scores_时间格式混乱"] = 200

                                                      
    b = behavior.copy()
    b["在线学习时长"] = b["在线学习时长"].astype(object)
    idx = b.sample(30, random_state=14).index
    b.loc[idx, "在线学习时长"] = b.loc[idx, "在线学习时长"].map(lambda v: f"{v}分钟")
    planted["behavior_时长文本"] = len(idx)

                
    idx = b.sample(20, random_state=15).index
    b.loc[idx, "在线学习时长"] = -30
    planted["behavior_时长负数"] = len(idx)

               
    idx = b.sample(25, random_state=16).index
    b.loc[idx, "作业提交次数"] = None
    planted["behavior_作业提交缺失"] = len(idx)

                  
    idx = b.sample(15, random_state=17).index
    b.loc[idx, "缺勤次数"] = 20
    b.loc[idx, "出勤次数"] = -4
    planted["behavior_缺勤越界"] = len(idx)

    return students, scores, b, planted

def main():
                                           
                                
    if (cfg.RAW_DIR / "scores.csv").exists() and "--force" not in sys.argv:
        print("[跳过] data/raw 下已有原始数据，直接沿用。")
        print("       需从零重新生成请执行：python step1_make_raw_data.py --force")
        print("       注意：重建后的埋点数与说明书中的统计口径会有细微差异。")
        return

    cfg.RAW_DIR.mkdir(parents=True, exist_ok=True)
    cfg.OUT_DIR.mkdir(parents=True, exist_ok=True)

    students = make_students(cfg.STUDENT_CNT)
    scores = make_scores(students)
    behavior = make_behavior(students)

    students, scores, behavior, planted = inject_dirty(students, scores, behavior)

    for df, name in [(students, "students"), (scores, "scores"), (behavior, "behavior")]:
        path = cfg.RAW_DIR / f"{name}.csv"
        df.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"[OK] {path.name}: {len(df)} 行 × {len(df.columns)} 列")

    with open(cfg.OUT_DIR / "脏数据清单.json", "w", encoding="utf-8") as f:
        json.dump(planted, f, ensure_ascii=False, indent=2)
    print("[OK] output/脏数据清单.json（后面清洗完拿它对账）")

if __name__ == "__main__":
    main()
