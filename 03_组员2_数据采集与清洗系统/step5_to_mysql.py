import config as cfg
import pandas as pd

TABLES = {
    "students": ("students_clean.csv", """
CREATE TABLE IF NOT EXISTS students (
  student_id   VARCHAR(20)  NOT NULL COMMENT '学号',
  student_name  VARCHAR(20)  NOT NULL COMMENT '姓名',
  gender       VARCHAR(4)   NOT NULL COMMENT '性别',
  class_name   VARCHAR(20)  NOT NULL COMMENT '班级',
  major        VARCHAR(30)  NOT NULL COMMENT '专业',
  enroll_year  SMALLINT     NOT NULL COMMENT '入学年份',
  second_credit      DECIMAL(5,1)  NULL COMMENT '二课学分',
  participate_minutes DECIMAL(12,2) NULL COMMENT '二课参与时长(分钟)',
  thought_credit     DECIMAL(5,1)  NULL COMMENT '思想学分',
  volunteer_credit   DECIMAL(5,1)  NULL COMMENT '志愿学分',
  PRIMARY KEY (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学生主表';
"""),
    "scores": ("scores_clean.csv", """
CREATE TABLE IF NOT EXISTS scores (
  student_id  VARCHAR(20) NOT NULL COMMENT '学号',
  course_id   VARCHAR(10) NOT NULL COMMENT '课程号',
  course_name VARCHAR(30) NOT NULL COMMENT '课程名',
  term        VARCHAR(15) NOT NULL COMMENT '学期',
  usual_score DECIMAL(5,1) NOT NULL COMMENT '平时成绩',
  final_score DECIMAL(5,1) NOT NULL COMMENT '期末成绩',
  total_score DECIMAL(5,1) NOT NULL COMMENT '总评成绩',
  credit      DECIMAL(3,1) NOT NULL COMMENT '学分',
  entry_date  DATE         NULL COMMENT '录入日期',
  absent_flag TINYINT      NOT NULL DEFAULT 0 COMMENT '缺考标记',
  PRIMARY KEY (student_id, course_id),
  KEY idx_course (course_id),
  KEY idx_total (total_score)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程成绩表';
"""),
    "behavior": ("behavior_clean.csv", """
CREATE TABLE IF NOT EXISTS behavior (
  student_id    VARCHAR(20) NOT NULL COMMENT '学号',
  course_id     VARCHAR(10) NOT NULL COMMENT '课程号',
  attend_cnt    SMALLINT    NOT NULL COMMENT '出勤次数',
  absent_cnt    SMALLINT    NOT NULL COMMENT '缺勤次数',
  homework_cnt  SMALLINT    NOT NULL COMMENT '作业提交次数',
  online_minutes DECIMAL(8,1) NOT NULL COMMENT '在线学习时长(分钟)',
  collect_time  DATETIME    NULL COMMENT '采集时间',
  PRIMARY KEY (student_id, course_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学习行为表';
"""),
    "student_summary": ("student_summary.csv", """
CREATE TABLE IF NOT EXISTS student_summary (
  student_id     VARCHAR(20) NOT NULL COMMENT '学号',
  student_name    VARCHAR(20) NOT NULL COMMENT '姓名',
  class_name     VARCHAR(20) NOT NULL COMMENT '班级',
  course_cnt     SMALLINT    NOT NULL COMMENT '课程数',
  avg_score      DECIMAL(5,1) NOT NULL COMMENT '平均分',
  min_score      DECIMAL(5,1) NOT NULL COMMENT '最低分',
  fail_cnt       SMALLINT    NOT NULL COMMENT '挂科数',
  absent_cnt     SMALLINT    NOT NULL COMMENT '缺考次数',
  avg_attend     DECIMAL(5,1) NOT NULL COMMENT '平均出勤',
  online_total   DECIMAL(9,1) NOT NULL COMMENT '在线时长合计',
  warning_label  TINYINT     NOT NULL COMMENT '预警标签 1=预警',
  PRIMARY KEY (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学生汇总（预警建模标签来源）';
"""),
}

               
COLMAP = {
    "students": {"学号": "student_id", "姓名": "student_name",
                 "性别": "gender", "班级": "class_name", "专业": "major", "入学年份": "enroll_year",
                 "二课学分": "second_credit", "参与时长": "participate_minutes",
                 "思想学分": "thought_credit", "志愿学分": "volunteer_credit"},
    "scores": {"学号": "student_id", "课程号": "course_id", "课程名": "course_name",
               "学期": "term", "平时成绩": "usual_score", "期末成绩": "final_score",
               "总评成绩": "total_score", "学分": "credit", "录入时间": "entry_date",
               "缺考": "absent_flag"},
    "behavior": {"学号": "student_id", "课程号": "course_id", "出勤次数": "attend_cnt",
                 "缺勤次数": "absent_cnt", "作业提交次数": "homework_cnt",
                 "在线学习时长": "online_minutes", "采集时间": "collect_time"},
    "student_summary": {"学号": "student_id", "姓名": "student_name", "班级": "class_name",
                        "课程数": "course_cnt", "平均分": "avg_score", "最低分": "min_score",
                        "挂科数": "fail_cnt", "缺考次数": "absent_cnt", "平均出勤": "avg_attend",
                        "在线时长合计": "online_total", "预警标签": "warning_label"},
}

def q(v):
    if pd.isna(v) or v == "" or v is None:
        return "NULL"
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"

def build_sql():
    parts = ["SET NAMES utf8mb4;",
             f"CREATE DATABASE IF NOT EXISTS {cfg.DB_CONFIG['database']} "
             f"DEFAULT CHARSET utf8mb4;",
             f"USE {cfg.DB_CONFIG['database']};"]
    for table, (csv_name, ddl) in TABLES.items():
        df = pd.read_csv(cfg.CLEAN_DIR / csv_name, dtype=str)
        df = df.rename(columns=COLMAP[table])
        df = df.loc[:, ~df.columns.duplicated()]                        
        cols = list(df.columns)
                                     
        parts.append(f"DROP TABLE IF EXISTS {table};")
        parts.append(ddl.strip())
        for _, r in df.iterrows():
            vals = ", ".join(q(r[c]) for c in cols)
            parts.append(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({vals});")
        parts.append(f"-- {table}: {len(df)} 行\n")
    return "\n".join(parts)

def try_mysql(sql_text):
    try:
        import pymysql
    except ImportError:
        return False, "未安装 pymysql（pip install pymysql），已改为只导出 SQL 文件"
    try:
        conn = pymysql.connect(**cfg.DB_CONFIG)
    except Exception as e:
        return False, f"连接数据库失败（{e}），已改为只导出 SQL 文件"
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS {cfg.DB_CONFIG['database']} "
                        f"DEFAULT CHARSET utf8mb4")
            conn.select_db(cfg.DB_CONFIG["database"])
            for stmt in sql_text.split(";\n"):
                                                   
                                                     
                s = "\n".join(
                    line for line in stmt.splitlines()
                    if not line.strip().startswith("--")
                ).strip().rstrip(";")
                if not s or s.startswith("SET NAMES") or "CREATE DATABASE" in s or s.startswith("USE "):
                    continue
                cur.execute(s)
        conn.commit()
        return True, "已自动建库建表并导入数据"
    finally:
        conn.close()

def main():
    cfg.OUT_DIR.mkdir(parents=True, exist_ok=True)
    sql = build_sql()
    path = cfg.OUT_DIR / "建表与导入.sql"
    path.write_text(sql, encoding="utf-8")
    print(f"[OK] {path}（{len(sql.splitlines())} 行语句）")
    ok, msg = try_mysql(sql)
    print(("[完成] " if ok else "[提示] ") + msg)

if __name__ == "__main__":
    main()
