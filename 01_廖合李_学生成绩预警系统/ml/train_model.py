import json
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import GridSearchCV, GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

import data_utils as du

BASE = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE / "models"
MODEL_DIR.mkdir(exist_ok=True)

TEST_SIZE = 0.2
SEED = 42
CV_SEEDS = [42, 7, 13, 2024, 99]
                              
SIMPLICITY = {"lr": 0, "dt": 1, "rf": 2}
                              
                                
COURSE_Q = {"high": 0.90, "mid": 0.78, "low": 0.60}
                               
STUDENT_Q = {"high": 0.95, "mid": 0.85, "low": 0.70}

def build(kind):
    """不使用 class_weight：阈值由容量决定，概率保持可解释（贴近真实不及格率）。"""
    if kind == "lr":
        return LogisticRegression(max_iter=3000, random_state=SEED)
    if kind == "dt":
        return DecisionTreeClassifier(max_depth=5, min_samples_leaf=10,
                                      random_state=SEED)
    return RandomForestClassifier(n_estimators=300, min_samples_leaf=5,
                                  random_state=SEED, n_jobs=1)

def curve_points(fpr, tpr, n=40):
    idx = np.linspace(0, len(fpr) - 1, min(n, len(fpr))).astype(int)
    return [{"x": round(float(fpr[i]), 4), "y": round(float(tpr[i]), 4)} for i in idx]

def evaluate(pipe, X_te, y_te, capacity):
    prob = pipe.predict_proba(X_te)[:, 1]
    thr = float(np.quantile(prob, 1 - capacity))
    pred = (prob >= thr).astype(int)
    fpr, tpr, _ = roc_curve(y_te, prob)
    return {
        "threshold": round(thr, 4),
        "accuracy": round(float(accuracy_score(y_te, pred)), 4),
        "precision": round(float(precision_score(y_te, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_te, pred)), 4),
        "f1": round(float(f1_score(y_te, pred)), 4),
        "auc": round(float(roc_auc_score(y_te, prob)), 4),
        "confusion": confusion_matrix(y_te, pred, labels=[0, 1]).tolist(),
        "roc": curve_points(fpr, tpr),
    }

def main():
    df = du.load_scores()
    X, y, groups = df[du.FEATURES], df[du.TARGET], df["student_id"]

    tr, te = next(GroupShuffleSplit(n_splits=1, test_size=TEST_SIZE,
                                    random_state=SEED).split(X, y, groups))
    X_tr, X_te = X.iloc[tr], X.iloc[te]
    y_tr, y_te = y.iloc[tr], y.iloc[te]
    g_tr = groups.iloc[tr]
    print(f"训练 {len(tr)} 条 / 测试 {len(te)} 条，"
          f"学生不重叠：{len(set(groups.iloc[tr]) & set(groups.iloc[te])) == 0}")

    specs = [("lr", "逻辑回归"), ("dt", "决策树"), ("rf", "随机森林")]
    results, fitted = [], {}
    capacity = float(y.mean())

                 
    lr_pipe = Pipeline([("pre", du.build_preprocessor()), ("clf", build("lr"))])
    grid = {"clf__C": [0.01, 0.1, 1, 10], "clf__solver": ["liblinear", "lbfgs"]}
    gs = GridSearchCV(lr_pipe, grid, cv=GroupKFold(n_splits=4),
                      scoring="roc_auc", n_jobs=1)
    gs.fit(X_tr, y_tr, groups=g_tr)
    print(f"逻辑回归最优参数 {gs.best_params_}，交叉验证 AUC={gs.best_score_:.4f}")

    for key, name in specs:
        if key == "lr":
            pipe, params = gs.best_estimator_, gs.best_params_
        else:
            pipe = Pipeline([("pre", du.build_preprocessor()), ("clf", build(key))])
            pipe.fit(X_tr, y_tr)
            params = None
        fitted[key] = pipe
        r = evaluate(pipe, X_te, y_te, capacity)

                                            
        aucs = []
        for seed in CV_SEEDS:
            tr_s, te_s = next(GroupShuffleSplit(n_splits=1, test_size=TEST_SIZE,
                                                random_state=seed).split(X, y, groups))
            p = Pipeline([("pre", du.build_preprocessor()), ("clf", build(key))])
            if key == "lr" and params:
                p.set_params(**params)
            p.fit(X.iloc[tr_s], y.iloc[tr_s])
            aucs.append(roc_auc_score(y.iloc[te_s], p.predict_proba(X.iloc[te_s])[:, 1]))
        r.update({"key": key, "name": name, "params": params,
                  "cv_mean": round(float(np.mean(aucs)), 4),
                  "cv_std": round(float(np.std(aucs)), 4)})
        results.append(r)
        print(f"  {name:5s} AUC={r['auc']:.4f} "
              f"（5 次分组划分 {r['cv_mean']:.4f}±{r['cv_std']:.4f}） "
              f"P={r['precision']:.4f} R={r['recall']:.4f} F1={r['f1']:.4f}")

                                                  
    best_auc = max(r["cv_mean"] for r in results)
    candidates = [r for r in results if best_auc - r["cv_mean"] <= 0.03]
    best = sorted(candidates, key=lambda r: SIMPLICITY[r["key"]])[0]
    print(f"选定模型：{best['name']}"
          f"（平均 AUC {best['cv_mean']:.4f}，"
          f"{'与最优差距在 0.03 内，取最简洁者' if best['cv_mean'] < best_auc else 'AUC 最高'}）")

           
    names = du.feature_names(fitted["lr"].named_steps["pre"])
    lr_coef = fitted["lr"].named_steps["clf"].coef_[0]
    rf_imp = fitted["rf"].named_steps["clf"].feature_importances_
    importance = [{"name": n, "coef": round(float(c), 4),
                   "rf": round(float(v), 4)}
                  for n, c, v in zip(names, lr_coef, rf_imp)]
    importance.sort(key=lambda d: -abs(d["coef"]))

          
    course_stats = []
    for cname, g in df.groupby("course_name"):
        course_stats.append({
            "course_name": cname,
            "records": int(len(g)),
            "students": int(g["student_id"].nunique()),
            "fail_rate": round(float(g["at_risk"].mean()), 4),
            "avg_score": round(float(g["total_score"].mean()), 2),
        })
    course_stats.sort(key=lambda d: -d["fail_rate"])

                         
    deploy = Pipeline([("pre", du.build_preprocessor()), ("clf", build(best["key"]))])
    if best["key"] == "lr" and best["params"]:
        deploy.set_params(**best["params"])
    deploy.fit(X, y)

    prob_all = deploy.predict_proba(X)[:, 1]
    course_thr = {k: float(np.quantile(prob_all, q)) for k, q in COURSE_Q.items()}

            
                                            
                                     
    df = df.assign(risk_prob=prob_all)
    agg = df.groupby("student_id")["risk_prob"].mean().rename("risk_prob")
    expect = df.groupby("student_id")["risk_prob"].sum().rename("expect_fail")
    stu = du.load_students().merge(agg, left_on="student_id",
                                   right_index=True, how="left")
    stu = stu.merge(expect, left_on="student_id", right_index=True, how="left")
    stu_auc = roc_auc_score(stu["risk_label"], stu["risk_prob"])
    capacity = float(stu["risk_label"].mean())
    k = max(1, int(round(len(stu) * capacity)))
    top = stu.sort_values("risk_prob", ascending=False).head(k)
    top_prec = float(top["risk_label"].mean())
    top_rec = float(top["risk_label"].sum() / stu["risk_label"].sum())

    stu_thr = {kk: float(np.quantile(stu["risk_prob"], q)) for kk, q in STUDENT_Q.items()}

    def level_counts(probs, thr):
        return {
            "high": int((probs >= thr["high"]).sum()),
            "mid": int(((probs >= thr["mid"]) & (probs < thr["high"])).sum()),
            "low": int(((probs >= thr["low"]) & (probs < thr["mid"])).sum()),
        }

    course_levels = level_counts(prob_all, course_thr)
    student_levels = level_counts(stu["risk_prob"], stu_thr)

    metrics = {
        "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "dataset": {
            "records": int(len(df)),
            "students": int(df["student_id"].nunique()),
            "courses": int(df["course_name"].nunique()),
            "fail_rate": round(float(df["at_risk"].mean()), 4),
            "warn_students": int(stu["risk_label"].sum()),
            "warn_rate": round(float(stu["risk_label"].mean()), 4),
        },
        "split": {
            "method": "按学生分组划分（GroupShuffleSplit）",
            "test_size": TEST_SIZE,
            "train_records": int(len(tr)),
            "test_records": int(len(te)),
            "train_students": int(g_tr.nunique()),
            "test_students": int(groups.iloc[te].nunique()),
            "cv": "GroupKFold(4)",
            "cv_auc": round(float(gs.best_score_), 4),
        },
        "algorithms": results,
        "best": best["key"],
        "best_name": best["name"],
        "feature_importance": importance,
        "course_stats": course_stats,
        "thresholds": {
            "course": {kk: round(v, 4) for kk, v in course_thr.items()},
            "student": {kk: round(v, 4) for kk, v in stu_thr.items()},
        },
        "levels": {"course": course_levels, "student": student_levels},
        "student_level": {
            "auc": round(float(stu_auc), 4),
            "capacity": round(capacity, 4),
            "top_k": k,
            "top_precision": round(top_prec, 4),
            "top_recall": round(top_rec, 4),
        },
    }

    joblib.dump(deploy, MODEL_DIR / "best_model.joblib")
    (MODEL_DIR / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n学生级聚合 AUC={stu_auc:.4f}，按容量 {capacity*100:.0f}% 取前 {k} 名："
          f"精确率 {top_prec:.4f}、召回率 {top_rec:.4f}")
    print("课程级分级人数:", course_levels, "共", len(prob_all))
    print("学生级分级人数:", student_levels, "共", len(stu))
    print("阈值:", metrics["thresholds"])
    print(f"已保存 {MODEL_DIR / 'best_model.joblib'} 与 metrics.json")

if __name__ == "__main__":
    main()
