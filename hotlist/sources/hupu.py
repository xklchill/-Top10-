from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_text
from hotlist.util import clean_text

HOT_URL = "https://bbs.hupu.com/all-gambia"
THIN = "步行街热帖列表只有标题和亮回复数，正文在原文页。"
POST_HREF = re.compile(r"/(\d+)\.html(?:$|\?)")


def parse_hupu(html: str) -> list[HotItem]:
    soup = BeautifulSoup(html or "", "html.parser")
    items: list[HotItem] = []
    seen: set[str] = set()
    for block in soup.select("div.list-item"):
        link = block.select_one("div.t-info a[href]")
        if link is None:
            continue
        match = POST_HREF.search(link.get("href") or "")
        if match is None:
            continue
        post_id = match.group(1)
        if post_id in seen:
            continue
        seen.add(post_id)
        title = clean_text(link.get_text(" ", strip=True))
        if not title:
            continue
        bits = []
        for selector in (".t-lights", ".t-replies"):
            node = block.select_one(selector)
            text = clean_text(node.get_text()) if node else ""
            if text:
                bits.append(text)
        items.append(
            HotItem(
                id=post_id,
                rank=len(items) + 1,
                title=title,
                url=f"https://bbs.hupu.com/{post_id}.html",
                heat=" · ".join(bits) or None,
                thin=True,
                thin_reason=THIN,
            )
        )
        if len(items) >= 10:
            break
    if not items:
        raise SourceError("虎扑步行街没有解析到热帖。")
    return items


class HupuSource(Source):
    id = "hupu"
    name = "虎扑步行街热帖"
    blurb = "虎扑步行街热帖"
    accent = "#c01d2f"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        html = await request_text(client, HOT_URL, referer="https://bbs.hupu.com/")
        return parse_hupu(html)


hupu = HupuSource()
