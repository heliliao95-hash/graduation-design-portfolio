from pathlib import Path

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data"

      
NUM_FEATURES = ["attendance", "absence", "homework", "online_min", "credit", "prior_avg"]
      
CAT_FEATURES = ["gender", "class_name", "course_name"]
FEATURES = NUM_FEATURES + CAT_FEATURES
TARGET = "at_risk"

              
FEATURE_CN = {
    "attendance": "出勤次数",
    "absence": "缺勤次数",
    "homework": "作业提交次数",
    "online_min": "在线学习时长",
    "credit": "课程学分",
    "prior_avg": "前序学期平均分",
    "gender": "性别",
    "class_name": "班级",
    "course_name": "课程",
}

TERM_ORDER = {"2025-2026-1": 1, "2025-2026-2": 2, "2026-2027-1": 3}

def add_prior_avg(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["_t"] = df["term"].map(TERM_ORDER).fillna(99)
    df = df.sort_values(["student_id", "_t"]).reset_index(drop=True)
    prior = []
    for _sid, g in df.groupby("student_id", sort=False):
        history = []
        for total in g["total_score"]:
            prior.append(float(sum(history) / len(history)) if history else float("nan"))
            history.append(total)
    df["prior_avg"] = prior
    return df.drop(columns=["_t"])

def load_scores(with_prior: bool = True) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "scores.csv", encoding="utf-8-sig")
    df["student_id"] = df["student_id"].astype(str)
    if with_prior and "prior_avg" not in df.columns:
        df = add_prior_avg(df)
    return df

def load_students() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "students.csv", encoding="utf-8-sig")
    df["student_id"] = df["student_id"].astype(str)
    return df

def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer([
        ("num", Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), NUM_FEATURES),
        ("cat", Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), CAT_FEATURES),
    ])

def feature_names(fitted_pre: ColumnTransformer) -> list[str]:
    out = list(NUM_FEATURES)
    for name in fitted_pre.named_transformers_["cat"].named_steps["encode"] \
            .get_feature_names_out(CAT_FEATURES):
        parts = name.split("_", 1)
        col = parts[0]
        val = parts[1] if len(parts) > 1 else ""
        out.append(f"{FEATURE_CN.get(col, col)}={val}")
    return out
