from __future__ import annotations

import xml.etree.ElementTree as ET

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_text
from hotlist.util import clean_text, clip, fmt_iso, html_to_text, http_url

FEED_URL = "https://www.producthunt.com/feed"
ATOM = "{http://www.w3.org/2005/Atom}"
THIN = "这条 Product Hunt 只有标题和链接。公开订阅不含投票日榜。"


def _blurb(raw: str) -> str:
    lines = []
    for line in html_to_text(raw).splitlines():
        compact = line.replace(" ", "").lower()
        if compact in {"discussion|link", "discussion", "link"}:
            continue
        if "discussion" in line.lower() and "|" in line and len(line) < 40:
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def parse_producthunt(xml_text: str) -> list[HotItem]:
    try:
        root = ET.fromstring(xml_text or "")
    except ET.ParseError as exc:
        raise SourceError("Product Hunt 订阅格式无法识别。") from exc
    entries = root.findall(f"{ATOM}entry")
    if not entries:
        raise SourceError("Product Hunt 公开订阅没有条目。投票日榜需要 API Key，这里没有登录。")

    items: list[HotItem] = []
    for entry in entries:
        title = clean_text((entry.findtext(f"{ATOM}title") or ""))
        link = entry.find(f"{ATOM}link")
        url = http_url(link.get("href") if link is not None else None)
        if not title or not url:
            continue
        raw_id = clean_text(entry.findtext(f"{ATOM}id") or "")
        item_id = raw_id.rsplit("/", 1)[-1] or str(len(items) + 1)
        body = _blurb(entry.findtext(f"{ATOM}content") or "")
        author = clean_text(entry.findtext(f"{ATOM}author/{ATOM}name") or "")
        items.append(
            HotItem(
                id=item_id[:80],
                rank=len(items) + 1,
                title=title,
                url=url,
                summary=clip(body.replace("\n", " "), 110) if body else None,
                content=clip(body, 1200) if body else None,
                author=author or None,
                time=fmt_iso(entry.findtext(f"{ATOM}published") or ""),
                thin=not body,
                thin_reason=None if body else THIN,
            )
        )
        if len(items) >= 10:
            break
    if not items:
        raise SourceError("Product Hunt 公开订阅没有解析到产品。")
    return items


class ProductHuntSource(Source):
    id = "producthunt"
    name = "Product Hunt"
    blurb = "Product Hunt 公开订阅"
    accent = "#da552f"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        xml_text = await request_text(
            client,
            FEED_URL,
            accept_language="en-US,en;q=0.9",
        )
        return parse_producthunt(xml_text)


producthunt = ProductHuntSource()
