#!/usr/bin/env python3
"""Stateless scheduled check; runs in GitHub Actions, writes docs/status.json + docs/index.html."""
import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
STATUS = DOCS / "status.json"
TARGET = os.environ.get("TARGET_URL", "https://luvyf.github.io/wsl-cloud-config/")


def check(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "wsl-cloud-kit/1.0"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            code, body = resp.status, resp.read(4096)
        ok = 200 <= code < 400
        err = ""
    except urllib.error.HTTPError as e:
        code, body, ok, err = e.code, b"", False, str(e)
    except Exception as e:  # noqa: BLE001
        code, body, ok, err = 0, b"", False, str(e)
    return {
        "ts": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "url": url,
        "status": code,
        "latency_ms": round((time.monotonic() - t0) * 1000, 1),
        "bytes": len(body),
        "ok": ok,
        "error": err,
    }


def main() -> None:
    DOCS.mkdir(exist_ok=True)
    data = json.loads(STATUS.read_text()) if STATUS.exists() else {"checks": []}
    checks = ([check(TARGET)] + data.get("checks", []))[:30]
    data = {"updated_at": checks[0]["ts"], "target": TARGET, "checks": checks}
    STATUS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")

    rows = "".join(
        f"<tr><td>{c['ts']}</td><td>{c['status']}</td><td>{c['latency_ms']} ms</td>"
        f"<td>{'OK' if c['ok'] else 'FAIL'}</td><td>{c['error']}</td></tr>"
        for c in checks
    )
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>WSL Cloud Status</title>
  <style>
    body{{font:15px/1.6 system-ui,sans-serif;max-width:900px;margin:48px auto;padding:0 20px;color:#222}}
    table{{border-collapse:collapse;width:100%;margin-top:20px}}
    th,td{{border:1px solid #ddd;padding:8px 10px;text-align:left;font-size:13px}}
    th{{background:#f6f6f6}}
    .ok{{color:#1a7f37;font-weight:600}} .fail{{color:#cf222e;font-weight:600}}
    code{{background:#f2f2f2;padding:2px 6px;border-radius:4px}}
  </style>
</head>
<body>
  <h1>WSL Cloud Status</h1>
  <p>由 GitHub Actions 定时巡检生成，零本地常驻内存。目标：<code>{TARGET}</code></p>
  <p>最近更新：{data['updated_at']} · 共 {len(checks)} 条记录</p>
  <table><thead><tr><th>时间</th><th>HTTP</th><th>耗时</th><th>结果</th><th>错误</th></tr></thead>
  <tbody>{rows}</tbody></table>
</body>
</html>
"""
    (DOCS / "index.html").write_text(html)
    print(f"checked {TARGET} -> {checks[0]['status']} ({checks[0]['latency_ms']} ms)")


if __name__ == "__main__":
    main()
