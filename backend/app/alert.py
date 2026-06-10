"""多渠道推送：微信(Server酱) / 邮箱(QQ·163 SMTP) / Telegram。

全部用环境变量配置（可写在 backend/.env，见 .env.example）。
任一渠道未配置就自动跳过；国内渠道(Server酱/邮箱)不需要 VPN。

测试：
    cd backend
    ALERT_ALWAYS=1 python -m app.alert --test   # 用最新快照发一条测试
"""
from __future__ import annotations

import json
import os
import smtplib
import ssl
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formataddr
from pathlib import Path

import requests

LIGHT_EMOJI = {"green": "🟢", "yellow": "🟡", "red": "🔴"}
BAND_CN = {"bullish": "偏牛", "neutral": "中性", "risk": "高风险"}


# --------------------------------------------------------------------------- #
# .env 加载（新手友好：把密钥写进 backend/.env 即可，无需每次 export）
# --------------------------------------------------------------------------- #
def load_env_file(path: Path | None = None) -> None:
    path = path or (Path(__file__).resolve().parent.parent / ".env")
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


# --------------------------------------------------------------------------- #
# 消息组装
# --------------------------------------------------------------------------- #
def build_message(latest: dict) -> tuple[str, str]:
    light = latest["signal_light"]
    score = latest["composite_score"]
    emoji = LIGHT_EMOJI[light]
    title = (
        f"【美股牛熊】{emoji} {score}分·{BAND_CN[latest['composite_band']]} "
        f"信号{latest['signal_pct']}% {latest['as_of']}"
    )
    reg = latest["regime"]
    fired = [i for i in latest["indicators"] if i["triggered"]]
    fired_lines = "\n".join(
        f"- 🔴 {i['label']} = {i['value']}" for i in fired
    ) or "- （无触发）"
    body = (
        f"**美股牛熊监控 {latest['as_of']}**\n\n"
        f"综合分：{score}（{BAND_CN[latest['composite_band']]}）\n"
        f"信号灯：{emoji} {latest['signal_pct']}%（{latest['triggered']}/{latest['total_indicators']} 触发）\n"
        f"标普500：{latest['spx']}\n"
        f"区制：{'牛市' if reg['state']=='bull' else '熊市'}（自 {reg['since']}）｜P(熊市) {reg['p_bear']}\n"
        f"拐点临近度：{latest['turning_point_proximity']}\n\n"
        f"已触发信号（{len(fired)}）：\n{fired_lines}\n\n"
        f"⚠️ 风险温度计，非交易信号"
    )
    return title, body


# --------------------------------------------------------------------------- #
# 各渠道
# --------------------------------------------------------------------------- #
def send_serverchan(title: str, body: str) -> str | None:
    key = os.environ.get("SCT_SENDKEY")
    if not key:
        return None
    try:
        r = requests.post(
            f"https://sctapi.ftqq.com/{key}.send",
            data={"title": title, "desp": body}, timeout=10)
        ok = r.ok and r.json().get("code", -1) == 0
        return "Server酱 ✓" if ok else f"Server酱 ✗ {r.text[:80]}"
    except Exception as exc:  # noqa: BLE001
        return f"Server酱 ✗ {exc}"


def send_email(title: str, body: str) -> str | None:
    user = os.environ.get("MAIL_USER")
    pwd = os.environ.get("MAIL_PASS")  # 授权码，不是登录密码
    if not user or not pwd:
        return None
    host = os.environ.get("MAIL_HOST", "smtp.qq.com")
    port = int(os.environ.get("MAIL_PORT", "465"))
    to = [a.strip() for a in os.environ.get("MAIL_TO", user).split(",") if a.strip()]
    timeout = int(os.environ.get("MAIL_TIMEOUT", "20"))

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = Header(title, "utf-8")
    msg["From"] = formataddr(("美股牛熊监控", user))
    msg["To"] = ",".join(to)

    def _via_ssl(p: int) -> None:
        with smtplib.SMTP_SSL(host, p, timeout=timeout,
                              context=ssl.create_default_context()) as s:
            s.login(user, pwd)
            s.sendmail(user, to, msg.as_string())

    def _via_starttls(p: int) -> None:
        with smtplib.SMTP(host, p, timeout=timeout) as s:
            s.ehlo(); s.starttls(context=ssl.create_default_context()); s.ehlo()
            s.login(user, pwd)
            s.sendmail(user, to, msg.as_string())

    # 先按配置端口(默认465 SSL)，失败再退回 587 STARTTLS
    errs = []
    for label, fn, p in [("SSL", _via_ssl, port), ("STARTTLS587", _via_starttls, 587)]:
        try:
            fn(p)
            return f"邮箱 ✓({label})"
        except Exception as exc:  # noqa: BLE001
            errs.append(f"{label}:{type(exc).__name__}")
    return f"邮箱 ✗ {'; '.join(errs)}"


def send_telegram(title: str, body: str) -> str | None:
    token = os.environ.get("TG_BOT_TOKEN")
    chat = os.environ.get("TG_CHAT_ID")
    if not token or not chat:
        return None
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": f"{title}\n\n{body}"}, timeout=10)
        return "Telegram ✓" if r.ok else f"Telegram ✗ {r.text[:80]}"
    except Exception as exc:  # noqa: BLE001
        return f"Telegram ✗ {exc}"


CHANNELS = [send_serverchan, send_email, send_telegram]


def should_send(latest: dict) -> bool:
    """默认仅在 黄/红灯 或 综合分>70 时推送；ALERT_ALWAYS=1 则每天都推（日报模式）。"""
    if os.environ.get("ALERT_ALWAYS"):
        return True
    return latest["signal_light"] != "green" or latest["composite_score"] > 70


def maybe_alert(latest: dict, *, force: bool = False) -> None:
    load_env_file()
    if not force and not should_send(latest):
        print("  [alert] 当前平静（绿灯且<70），未触发推送。设 ALERT_ALWAYS=1 可每日推。")
        return
    title, body = build_message(latest)
    results = [fn(title, body) for fn in CHANNELS]
    active = [r for r in results if r is not None]
    if not active:
        print("  [alert] 未配置任何推送渠道（见 backend/.env.example）。")
    else:
        print("  [alert] " + " | ".join(active))


# --------------------------------------------------------------------------- #
# 测试入口
# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    load_env_file()
    snap = Path(__file__).resolve().parent.parent / "data" / "snapshot" / "latest.json"
    if not snap.exists():
        raise SystemExit("请先运行 python run_daily.py 生成 latest.json")
    latest = json.loads(snap.read_text(encoding="utf-8"))
    t, b = build_message(latest)
    print("=== 将要发送的消息预览 ===")
    print(t)
    print(b)
    print("=== 发送结果 ===")
    maybe_alert(latest, force=True)
