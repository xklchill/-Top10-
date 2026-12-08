from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

CN = ZoneInfo("Asia/Shanghai")


def clean_text(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).replace("\u00a0", " ").split())


def clip(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def fmt_count(value: object, suffix: str) -> str | None:
    if value is None or value == "":
        return None
    try:
        num = int(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return None
    if num < 0:
        return None
    if num >= 100_000_000:
        text = f"{num / 100_000_000:.2f}".rstrip("0").rstrip(".")
        return f"{text}亿{suffix}"
    if num >= 10_000:
        text = f"{num / 10_000:.1f}".rstrip("0").rstrip(".")
        return f"{text}万{suffix}"
    return f"{num:,} {suffix}"


def fmt_ts(value: object) -> str | None:
    if value is None or value == "":
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if num > 10_000_000_000:
        num /= 1000
    if num <= 0:
        return None
    try:
        return datetime.fromtimestamp(num, CN).strftime("%Y-%m-%d %H:%M")
    except (OverflowError, OSError, ValueError):
        return None


def fmt_iso(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    text = re.sub(r"\.\d+", "", text.replace("Z", "+00:00"))
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=CN)
    try:
        return moment.astimezone(CN).strftime("%Y-%m-%d %H:%M")
    except (OverflowError, OSError, ValueError):
        return None


def now_cn_iso() -> str:
    return datetime.now(CN).isoformat(timespec="seconds")


def http_url(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    url = value.strip()
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("http://") or url.startswith("https://"):
        return url
    return None


def html_to_text(html: str) -> str:
    if not html or not str(html).strip():
        return ""
    soup = BeautifulSoup(str(html), "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text("\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def plain_markdown(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\r\n", "\n")
    text = re.sub(r"(?m)^#{1,6}\s*", "", text)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return text.strip()
