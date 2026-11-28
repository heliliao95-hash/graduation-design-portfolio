import csv
import re
import time
import urllib.error
import urllib.request
from datetime import datetime

import config as cfg

RETRY = 3                       
INTERVAL = 1.5                            

def fetch(url, retry=RETRY):
    req = urllib.request.Request(url, headers={
        "User-Agent": cfg.CRAWL_UA,
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    for attempt in range(1, retry + 1):
        try:
            with urllib.request.urlopen(req, timeout=cfg.CRAWL_TIMEOUT) as resp:
                raw = resp.read()
                return resp.status, raw, ""
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            msg = f"{type(e).__name__}: {e}"
            if attempt < retry:
                print(f"  第 {attempt} 次失败（{msg}），{INTERVAL}s 后重试")
                time.sleep(INTERVAL)
            else:
                return 0, b"", msg
    return 0, b"", "unknown"

def parse(html):
    title = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if m:
        title = re.sub(r"\s+", " ", m.group(1)).strip()
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", "\n", text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                                 
    clean, seen = [], set()
    for ln in lines:
        if len(ln) < 4 or not re.search(r"[\u4e00-\u9fa5A-Za-z0-9]", ln):
            continue
        if ln in seen:
            continue
        seen.add(ln)
        clean.append(ln)
    return title, clean[:30]

def main():
    cfg.RAW_DIR.mkdir(parents=True, exist_ok=True)
    crawl_dir = cfg.RAW_DIR / "crawl"
    crawl_dir.mkdir(parents=True, exist_ok=True)

    url = cfg.CRAWL_URL
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"[采集] 目标：{url}")
    status, raw, err = fetch(url)
    time.sleep(INTERVAL)

    rows = []
    if status and raw:
        html = raw.decode("utf-8", errors="ignore")
        html_path = crawl_dir / f"{stamp}.html"
        html_path.write_text(html, encoding="utf-8")                 
        title, lines = parse(html)
        for i, ln in enumerate(lines, 1):
            rows.append({
                "采集时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "来源URL": url,
                "状态码": status,
                "页面标题": title,
                "序号": i,
                "解析文本": ln,
                "存档文件": html_path.name,
            })
        print(f"[OK] 状态码 {status}，解析 {len(rows)} 条，原始文件 {html_path.name}")
    else:
        rows.append({
            "采集时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "来源URL": url,
            "状态码": 0,
            "页面标题": "",
            "序号": 0,
            "解析文本": "",
            "存档文件": "",
        })
        print(f"[跳过] 未取到数据（{err}）。记录状态后继续，不影响后续清洗。")

    log_path = cfg.RAW_DIR / "crawl_log.csv"
    exists = log_path.exists()
    with open(log_path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        if not exists:
            w.writeheader()
        w.writerows(rows)
    print(f"[OK] 采集日志已追加到 {log_path.name}")

if __name__ == "__main__":
    main()
