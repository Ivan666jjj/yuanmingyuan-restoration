#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每天把 77 景进度、等你处理的 issue、流水线状态发到邮箱。

只依赖标准库。GitHub Actions 里由 .github/workflows/daily-mail.yml 调用。

用法：
    python3 scripts/daily-mail.py                 # 正常发日报
    python3 scripts/daily-mail.py --dry-run       # 只打印 HTML，不发信
    python3 scripts/daily-mail.py --fail "原因"   # 发失败告警

环境变量：
    GITHUB_TOKEN        由 Actions 注入
    GITHUB_REPOSITORY   由 Actions 注入
    MAIL_USER           SMTP 账号（QQ 邮箱）
    MAIL_PASS           SMTP 授权码（不是登录密码）
    MAIL_TO             收件人，默认同 MAIL_USER
"""

import json
import os
import re
import smtplib
import ssl
import sys
import tempfile
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://ivan666jjj.github.io/yuanmingyuan-restoration/"
CST = timezone(timedelta(hours=8))
API = "https://api.github.com"

CLAIM_PREFIXES = ("[认领]", "认领：", "认领:", "[claim]", "claim：", "claim:")
ESCALATE_HOURS = 48  # 承诺的首次回应时限


# ---------- GitHub ----------

def gh(path, token):
    url = f"{API}{path}"
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "yuanmingyuan-daily-mail",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def gh_write(path, token, payload):
    req = urllib.request.Request(
        f"{API}{path}", data=json.dumps(payload).encode("utf-8"), method="PATCH",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "yuanmingyuan-daily-mail",
            "Content-Type": "application/json",
        })
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def state_done(repo, token, issue_no):
    """今天是否已经成功发送过。读不出来就当没发，宁可重发也不漏。"""
    if not issue_no or not token:
        return False
    try:
        j = gh(f"/repos/{repo}/issues/{issue_no}", token)
        first = ((j.get("body") or "").strip().split("\n") or [""])[0].strip()
        return first == datetime.now(CST).strftime("%Y-%m-%d")
    except Exception as exc:
        print(f"warn: state read failed: {exc}", file=sys.stderr)
        return False


def state_mark(repo, token, issue_no, now):
    if not issue_no or not token:
        return
    try:
        gh_write(f"/repos/{repo}/issues/{issue_no}", token,
                 {"body": f"{now:%Y-%m-%d}\n\n最后发送：{now:%Y-%m-%d %H:%M} 北京时间"})
    except Exception as exc:
        print(f"warn: state write failed: {exc}", file=sys.stderr)


def is_claim(issue):
    labels = [str(l.get("name", "")).lower() for l in issue.get("labels", [])]
    title = (issue.get("title") or "").strip().lower()
    return "claim" in labels or any(title.startswith(p) for p in CLAIM_PREFIXES)


def issue_kind(issue):
    """按模板判断这条 issue 想干什么，给邮件一句人话。"""
    body = (issue.get("body") or "").lower()
    title = issue.get("title") or ""
    if "submit-photo" in body or "投稿" in title:
        return "照片投稿"
    if "submit-3d" in body or "三维" in title or "3d" in title.lower():
        return "三维提交"
    if "revise" in body or "修订" in title or "修正" in title:
        return "修订申请"
    if is_claim(issue):
        return "认领"
    return "其他提议"


# ---------- 数据 ----------

def load_data():
    data = json.loads((ROOT / "src/data/scenes.json").read_text(encoding="utf-8"))
    scenes = data.get("scenes") or []
    claims = {}
    p = ROOT / "src/data/claims.json"
    snap = None
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            claims = raw.get("claims") or {}
            snap = raw.get("generatedAt")
        except json.JSONDecodeError:
            claims = {}
    return scenes, claims, snap


def hours_since(iso):
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return (datetime.now(timezone.utc) - dt).total_seconds() / 3600


# ---------- 视图 ----------

def bar(done, total, width=24):
    filled = round(width * done / total) if total else 0
    return "█" * filled + "░" * (width - filled)


def build_report(scenes, claims, issues, runs):
    done = [s for s in scenes if s.get("status") == "done"]
    claimed = [s for s in scenes if s.get("status") != "done" and claims.get(s["id"])]
    todo = [s for s in scenes if s.get("status") != "done" and not claims.get(s["id"])]

    open_issues = [
        i for i in issues
        if not i.get("pull_request") and not (i.get("title") or "").startswith("[总览]")
    ]
    urgent, pending = [], []
    for i in open_issues:
        h = hours_since(i.get("created_at"))
        if h is None:
            continue
        rec = {
            "num": i["number"],
            "title": (i.get("title") or "").strip()[:60],
            "user": (i.get("user") or {}).get("login", ""),
            "url": i.get("html_url", ""),
            "kind": issue_kind(i),
            "hours": h,
        }
        (urgent if h >= ESCALATE_HOURS else pending).append(rec)
    urgent.sort(key=lambda r: -r["hours"])
    pending.sort(key=lambda r: -r["hours"])

    failed = [
        r for r in runs
        if r.get("conclusion") == "failure"
        and (hours_since(r.get("created_at")) or 999) <= 24 * 7
    ]

    latest_deploy = next(
        (r for r in runs if (r.get("name") or "").startswith("Deploy")), None
    )
    deploy_note = "未知"
    if latest_deploy:
        deploy_note = f'{latest_deploy.get("conclusion") or latest_deploy.get("status")}（{(latest_deploy.get("created_at") or "")[:16].replace("T", " ")} UTC）'

    return {
        "done": done, "claimed": claimed, "todo": todo,
        "urgent": urgent, "pending": pending,
        "failed": failed, "deploy_note": deploy_note,
        "total": len(scenes),
    }


def render_html(rep, repo_url, now):
    total = rep["total"]
    n_done, n_claim, n_todo = len(rep["done"]), len(rep["claimed"]), len(rep["todo"])
    pct = round(n_done / total * 100) if total else 0

    def esc(s):
        return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    def rows(items, limit=12):
        out = []
        for r in items[:limit]:
            days = r["hours"] / 24
            age = f"{days:.1f} 天" if days >= 1 else f"{int(r['hours'])} 小时"
            color = "#b3261e" if r["hours"] >= ESCALATE_HOURS else "#5f6368"
            out.append(
                f'<tr>'
                f'<td style="padding:8px 10px;border-bottom:1px solid #eee;font-size:14px;color:#202124;">'
                f'<a href="{r["url"]}" style="color:#8c1d18;text-decoration:none;">#{r["num"]} {esc(r["title"])}</a>'
                f'<div style="font-size:12px;color:#80868b;margin-top:2px;">{esc(r["kind"])} · @{esc(r["user"])}</div></td>'
                f'<td style="padding:8px 10px;border-bottom:1px solid #eee;font-size:13px;color:{color};white-space:nowrap;">等了 {age}</td>'
                f'</tr>'
            )
        return "".join(out)

    urgent_block = ""
    if rep["urgent"]:
        urgent_block = f"""
  <h2 style="font-size:15px;color:#b3261e;margin:26px 0 8px;">需要你今天看（超过 {ESCALATE_HOURS} 小时未回应）</h2>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">{rows(rep['urgent'])}</table>"""

    pending_block = ""
    if rep["pending"]:
        pending_block = f"""
  <h2 style="font-size:15px;color:#3c4043;margin:26px 0 8px;">新的，还没超过 {ESCALATE_HOURS} 小时</h2>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">{rows(rep['pending'], 8)}</table>"""

    claim_list = "".join(
        f'<li style="margin:4px 0;font-size:13px;color:#3c4043;">{esc(s["name"])} · '
        f'{esc(s.get("garden", ""))} · @{esc(claims_user(s, rep))}</li>'
        for s in rep["claimed"]
    ) or '<li style="font-size:13px;color:#80868b;">暂无</li>'

    fail_block = ""
    if rep["failed"]:
        items = "".join(
            f'<li style="margin:4px 0;font-size:13px;">{esc(r.get("name"))} · '
            f'<a href="{r.get("html_url","")}" style="color:#8c1d18;">run</a></li>'
            for r in rep["failed"][:5]
        )
        fail_block = f"""
  <div style="margin-top:26px;padding:12px 14px;background:#fce8e6;border-left:3px solid #b3261e;">
    <div style="font-size:14px;font-weight:600;color:#b3261e;margin-bottom:6px;">流水线最近 7 天有失败</div>
    <ul style="margin:0;padding-left:18px;">{items}</ul>
  </div>"""

    snap_note = "未知"
    if rep.get("snap"):
        h = hours_since(rep["snap"])
        stamp = rep["snap"][:16].replace("T", " ")
        if h is None:
            snap_note = stamp + " UTC"
        elif h > 36:
            snap_note = f'<span style="color:#b3261e;">{stamp} UTC（已 {h/24:.0f} 天未刷新，可能过期）</span>'
        else:
            snap_note = f'{stamp} UTC'

    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#f5f3ef;">
<div style="max-width:620px;margin:0 auto;padding:28px 20px;font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;background:#f5f3ef;">
  <div style="font-size:12px;letter-spacing:.14em;color:#8c1d18;text-transform:uppercase;">圆明园数字复原计划</div>
  <div style="font-size:22px;color:#1f1f1f;margin:6px 0 2px;font-weight:600;">{now.strftime('%Y年%m月%d日')} 日报</div>
  <div style="font-size:12px;color:#80868b;">自动生成 · 数据截至 {now.strftime('%H:%M')} 北京时间</div>

  <div style="margin-top:22px;padding:18px 20px;background:#fff;border:1px solid #e6e2da;">
    <div style="font-size:13px;color:#5f6368;">已复原</div>
    <div style="font-size:30px;color:#1f1f1f;font-weight:600;line-height:1.2;">{n_done}<span style="font-size:16px;color:#80868b;font-weight:400;"> / {total} 景 · {pct}%</span></div>
    <div style="font-family:monospace;font-size:15px;color:#8c1d18;letter-spacing:1px;margin:8px 0 14px;">{bar(n_done, total)}</div>
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
      <tr>
        <td style="font-size:13px;color:#5f6368;">认领中 <b style="color:#1f1f1f;">{n_claim}</b></td>
        <td style="font-size:13px;color:#5f6368;">待认领 <b style="color:#1f1f1f;">{n_todo}</b></td>
        <td style="font-size:13px;color:#5f6368;">部署 <b style="color:#1f1f1f;">{esc(rep['deploy_note'])}</b></td>
      </tr>
    </table>
  </div>
{urgent_block}{pending_block}{fail_block}
  <h2 style="font-size:15px;color:#3c4043;margin:26px 0 8px;">进行中的认领</h2>
  <ul style="margin:0;padding-left:18px;">{claim_list}</ul>

  <div style="margin-top:30px;padding-top:14px;border-top:1px solid #e6e2da;font-size:12px;color:#80868b;line-height:1.7;">
    站点 <a href="{SITE}" style="color:#8c1d18;text-decoration:none;">{SITE}</a><br>
    进度墙 <a href="{repo_url}/issues/67" style="color:#8c1d18;text-decoration:none;">Issue #67</a> ·
    认领数据快照：{snap_note}<br>
    收件箱里没有这封信，就是流水线断了
  </div>
</div>
</body></html>"""


def claims_user(scene, rep):
    return rep_claims.get(scene["id"], "?")


def render_fail(reason, now, repo_url):
    snap_note = "未知"
    if rep.get("snap"):
        h = hours_since(rep["snap"])
        stamp = rep["snap"][:16].replace("T", " ")
        if h is None:
            snap_note = stamp + " UTC"
        elif h > 36:
            snap_note = f'<span style="color:#b3261e;">{stamp} UTC（已 {h/24:.0f} 天未刷新，可能过期）</span>'
        else:
            snap_note = f'{stamp} UTC'

    return f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#f5f3ef;">
<div style="max-width:620px;margin:0 auto;padding:28px 20px;font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;">
  <div style="padding:18px 20px;background:#fce8e6;border-left:3px solid #b3261e;">
    <div style="font-size:18px;color:#b3261e;font-weight:600;">圆明园日报没发出去</div>
    <div style="font-size:13px;color:#3c4043;margin-top:8px;">{now.strftime('%Y-%m-%d %H:%M')} 北京时间</div>
    <pre style="margin:12px 0 0;padding:10px;background:#fff;font-size:12px;color:#3c4043;white-space:pre-wrap;word-break:break-all;">{reason}</pre>
  </div>
  <div style="margin-top:16px;font-size:13px;color:#5f6368;">
    去看这次运行：<a href="{repo_url}/actions" style="color:#8c1d18;">{repo_url}/actions</a>
  </div>
</div>
</body></html>"""


# ---------- 发信 ----------

def send(subject, html):
    user = os.environ["MAIL_USER"]
    pwd = os.environ["MAIL_PASS"]
    to = os.environ.get("MAIL_TO") or user
    msg = MIMEMultipart("alternative")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = formataddr(("圆明园日报", user))
    msg["To"] = to
    msg["Date"] = formatdate(localtime=True)
    msg.attach(MIMEText(html, "html", "utf-8"))
    ctx = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.qq.com", 465, context=ctx, timeout=30) as s:
        s.login(user, pwd)
        s.sendmail(user, [to], msg.as_string())
    return to


def main():
    dry = "--dry-run" in sys.argv
    fail_reason = None
    if "--fail" in sys.argv:
        idx = sys.argv.index("--fail")
        fail_reason = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "unknown"

    now = datetime.now(CST)
    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "Ivan666jjj/yuanmingyuan-restoration")
    repo_url = f"https://github.com/{repo}"

    if fail_reason is not None:
        html = render_fail(fail_reason, now, repo_url)
        subject = f"[圆明园] 日报发送失败 {now:%m-%d}"
        if dry:
            print(html)
            return
        print("sent to", send(subject, html))
        return

    state_issue = int(os.environ.get("STATE_ISSUE", "0") or 0)
    if not dry and state_done(repo, token, state_issue):
        print(f"already sent today, skip (issue #{state_issue})")
        return

    scenes, claims, snap = load_data()
    issues, runs = [], []
    try:
        issues = gh(f"/repos/{repo}/issues?state=open&per_page=100", token)
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        print(f"warn: issues fetch failed: {exc}", file=sys.stderr)
    try:
        runs = gh(f"/repos/{repo}/actions/runs?per_page=30", token).get("workflow_runs", [])
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        print(f"warn: runs fetch failed: {exc}", file=sys.stderr)

    rep = build_report(scenes, claims, issues, runs)
    rep["snap"] = snap
    # 补认领人
    for s in rep["claimed"]:
        c = claims.get(s["id"]) or []
        if c:
            rep_claims[s["id"]] = (c[0].get("user") or "?")

    html = render_html(rep, repo_url, now)
    subject = (
        f"[圆明园] {now:%m-%d} 日报｜已复原 {len(rep['done'])}/{rep['total']}"
        f" · 认领中 {len(rep['claimed'])} · 待处理 {len(rep['urgent'])}"
    )
    if dry:
        out = Path(tempfile.gettempdir()) / "daily-mail-preview.html"
        out.write_text(html, encoding="utf-8")
        print("preview:", out)
        print(subject)
        print(f"urgent={len(rep['urgent'])} pending={len(rep['pending'])} claimed={len(rep['claimed'])} failed_runs={len(rep['failed'])}")
        return
    print("sent to", send(subject, html))
    state_mark(repo, token, state_issue, now)


rep_claims = {}

if __name__ == "__main__":
    main()
