from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"                          
CLEAN_DIR = BASE_DIR / "data" / "clean"                  
XLSX_DIR = CLEAN_DIR / "Excel查看"                                      
OUT_DIR = BASE_DIR / "output"                        

                                        
ROSTER_FILE = BASE_DIR / "data" / "roster_real.csv"
STUDENT_CNT = 607                                           
COURSE_LIST = [
    ("C001", "高等数学"),
    ("C002", "大学英语"),
    ("C003", "程序设计基础"),
    ("C004", "数据库原理"),
    ("C005", "Python数据分析"),
    ("C006", "大数据技术"),
]
TERM_LIST = ["2025-2026-1", "2025-2026-2", "2026-2027-1"]
SEED = 20261109                                                   

                                     
CRAWL_URL = "https://www.icourse163.org/"
CRAWL_TIMEOUT = 10
CRAWL_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

                                     
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "123456",
    "database": "grade_warning",
    "charset": "utf8mb4",
}

        
PASS_SCORE_MIN = 0
PASS_SCORE_MAX = 100
INCONSISTENT_GAP = 5
