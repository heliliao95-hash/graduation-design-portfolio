# 毕业设计小组作品集（去敏版）

本仓库收录三套毕业设计系统的干净源码版本，均已去除真实数据与代码注释，可直接在 VS Code 中运行。

## 目录结构

```text
01_廖合李_学生成绩预警系统
02_组员1_成绩可视化系统
03_组员2_数据采集与清洗系统
```

## 数据说明

三套系统统一使用合成数据：

- 607 名学生
- 3642 条课程成绩记录
- 学生姓名为“学生xxx”，不是真实姓名
- 不包含任何真实学号、成绩、联系方式

原版真实数据库 `warning_system` 未做任何修改。

## 运行环境

- Windows 10/11
- Python 3.11 及以上
- MySQL 8.0（仅第一套需要）
- VS Code 或任意终端

每套系统在自己的目录下执行命令，不要跨目录运行。

---

## 01 廖合李：学生成绩预警系统

### 技术栈

Flask、pandas、scikit-learn、PyMySQL、MySQL、joblib

### 启动 MySQL

默认连接配置：

```text
host: 127.0.0.1
port: 3307
user: warning_app
password: Warning@2027
database: warning_test
```

先确认 MySQL 已启动，并且存在 `warning_test` 数据库。首次运行会自动建表，并从 `data/students.csv`、`data/scores.csv` 导入合成数据。

如果本机配置不同，修改 `app.py` 顶部的 `MYSQL_CONFIG`，或设置环境变量 `WARN_DB_NAME`。

### 运行

```powershell
cd 01_廖合李_学生成绩预警系统
python -m pip install -r requirements.txt
python app.py
```

访问：

```text
http://127.0.0.1:5000
```

管理员账号：

```text
202414730125 / liaoheli123
```

### 功能

- 登录与角色权限
- 成绩总览
- 学生列表与详情
- 预警名单
- 模型训练与指标查看
- CSV 成绩导入
- 预警结果刷新

模型文件位于 `models/best_model.joblib`，指标位于 `models/metrics.json`。

---

## 02 组员1：成绩可视化系统

### 技术栈

Flask、pandas、NumPy、Chart.js

### 运行

```powershell
cd 02_组员1_成绩可视化系统
python -m pip install -r requirements.txt
python app.py
```

访问：

```text
http://127.0.0.1:5001
```

管理员账号：

```text
202414730127 / 000000
```

### 功能

- 成绩总览
- 课程成绩分布
- 学生成绩查询
- 行为数据分析
- 风险分析
- 多班级对比
- 图表导出

---

## 03 组员2：数据采集与清洗系统

### 技术栈

Python、Tkinter、pandas、NumPy、Matplotlib、MySQL（可选）

### 运行

```powershell
cd 03_组员2_数据采集与清洗系统
python -m pip install -r requirements.txt
python app.py
```

启动后会打开桌面窗口，包含：

- 运行全部步骤
- 打开输出文件夹
- 1 生成原始数据
- 2 采集网页（可选）
- 3 清洗数据
- 4 质量报告
- 5 导出建表 SQL

所有步骤均在界面内执行，运行日志实时显示。首次运行会重新生成合成原始数据，约需十几秒；“采集网页”需要联网，失败不会影响后续步骤。

### 输出

```text
output/
data/raw/
data/clean/
```

包括清洗后的 CSV、Excel、质量报告、图表和建表 SQL。

---

## 说明

- 本仓库为作品展示与答辩使用的去敏版本。
- 所有数据均为程序生成的合成数据。
- 演示账号密码仅用于本地演示，请勿用于生产环境。
- 原版源码与真实数据库均未修改。