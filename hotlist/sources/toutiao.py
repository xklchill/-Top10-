from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, fmt_count, http_url

HOT_URL = "https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc"
THIN = "今日头条热榜只有标题和链接，没有单独的摘要。"


def _heat(value: object) -> str | None:
    formatted = fmt_count(value, "热度")
    if formatted:
        return formatted
    text = clean_text(value)
    return text or None


def parse_toutiao(payload: object) -> list[HotItem]:
    if not isinstance(payload, dict):
        raise SourceError("今日头条热榜格式无法识别。")
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise SourceError("今日头条没有返回热榜。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("Title") or row.get("title"))
        cluster = clean_text(row.get("ClusterIdStr") or row.get("ClusterId"))
        url = f"https://www.toutiao.com/trending/{cluster}/" if cluster.isdigit() else http_url(row.get("Url"))
        if not title or not url:
            continue
        label = clean_text(row.get("Label"))
        category = clean_text(row.get("InterestCategory"))
        items.append(
            HotItem(
                id=cluster or str(len(items) + 1),
                rank=len(items) + 1,
                title=title,
                url=url,
                heat=_heat(row.get("HotValue")),
                category=category or None,
                tag=label or None,
                thin=True,
                thin_reason=THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class ToutiaoSource(Source):
    id = "toutiao"
    name = "今日头条热榜"
    blurb = "今日头条热榜"
    accent = "#f04142"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(client, HOT_URL, referer="https://www.toutiao.com/")
        return parse_toutiao(payload)


toutiao = ToutiaoSource()
