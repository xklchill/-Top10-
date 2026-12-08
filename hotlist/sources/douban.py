from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, http_url

HOT_URL = "https://movie.douban.com/j/search_subjects?type=movie&tag=%E7%83%AD%E9%97%A8&page_limit=10&page_start=0"
THIN = "豆瓣电影热门只提供片名、评分和条目链接。"


def parse_douban(payload: object) -> list[HotItem]:
    if not isinstance(payload, dict):
        raise SourceError("豆瓣热门格式无法识别。")
    rows = payload.get("subjects")
    if not isinstance(rows, list):
        raise SourceError("豆瓣没有返回热门电影。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("title"))
        url = http_url(row.get("url"))
        subject_id = clean_text(row.get("id"))
        if not title or not url or not subject_id.isdigit():
            continue
        rate = clean_text(row.get("rate"))
        items.append(
            HotItem(
                id=subject_id,
                rank=len(items) + 1,
                title=title,
                url=url,
                heat=f"{rate} 分" if rate else None,
                category="电影",
                thin=True,
                thin_reason=THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class DoubanSource(Source):
    id = "douban"
    name = "豆瓣热门"
    blurb = "豆瓣电影热门"
    accent = "#007722"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(client, HOT_URL, referer="https://movie.douban.com/")
        return parse_douban(payload)


douban = DoubanSource()
