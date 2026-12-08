from __future__ import annotations

import html

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, fmt_ts, http_url

HOT_URL = "https://tieba.baidu.com/hottopic/browse/topicList"


def parse_tieba(payload: object) -> list[HotItem]:
    if not isinstance(payload, dict):
        raise SourceError("贴吧热议格式无法识别。")
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    bang = data.get("bang_topic") if isinstance(data.get("bang_topic"), dict) else {}
    rows = bang.get("topic_list")
    if not isinstance(rows, list):
        raise SourceError("贴吧没有返回热议话题。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("topic_name"))
        topic_id = row.get("topic_id")
        if not title or topic_id is None:
            continue
        raw_url = html.unescape(clean_text(row.get("topic_url")))
        url = http_url(raw_url) or f"https://tieba.baidu.com/hottopic/browse/hottopic?topic_id={topic_id}"
        body = clean_text(row.get("topic_desc") or row.get("abstract"))
        items.append(
            HotItem(
                id=str(topic_id),
                rank=len(items) + 1,
                title=title,
                url=url,
                heat=fmt_count(row.get("discuss_num"), "讨论"),
                summary=clip(body, 90) if body else None,
                content=clip(body, 1200) if body else None,
                time=fmt_ts(row.get("create_time")),
                thin=not body,
                thin_reason=None if body else "这条贴吧热议只有标题和链接。",
            )
        )
        if len(items) >= 10:
            break
    return items


class TiebaSource(Source):
    id = "tieba"
    name = "贴吧热议"
    blurb = "百度贴吧热议话题"
    accent = "#2b4acb"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(client, HOT_URL, referer="https://tieba.baidu.com/")
        return parse_tieba(payload)


tieba = TiebaSource()
