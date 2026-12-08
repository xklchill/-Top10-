from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import APP_UA, Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, fmt_ts, http_url, plain_markdown

HOT_URL = "https://www.v2ex.com/api/topics/hot.json"
THIN = "V2EX 这条热门主题没有正文，只提供标题和链接。"


def parse_v2ex(payload: object) -> list[HotItem]:
    if isinstance(payload, dict):
        message = clean_text(payload.get("message"))
        raise SourceError(message or "V2EX 没有返回热门主题。")
    if not isinstance(payload, list):
        raise SourceError("V2EX 热门格式无法识别。")

    items: list[HotItem] = []
    for row in payload:
        if not isinstance(row, dict):
            continue
        title = clean_text(row.get("title"))
        url = http_url(row.get("url"))
        topic_id = row.get("id")
        if not title or not url or topic_id is None:
            continue
        body = plain_markdown(row.get("content") or "")
        node = row.get("node") or {}
        member = row.get("member") or {}
        category = clean_text(node.get("title")) if isinstance(node, dict) else ""
        author = clean_text(member.get("username")) if isinstance(member, dict) else ""
        items.append(
            HotItem(
                id=str(topic_id),
                rank=len(items) + 1,
                title=title,
                url=url,
                heat=fmt_count(row.get("replies"), "回复"),
                summary=clip(body.replace("\n", " "), 90) if body else None,
                content=clip(body, 2000) if body else None,
                category=category or None,
                author=author or None,
                time=fmt_ts(row.get("created")),
                thin=not body,
                thin_reason=None if body else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class V2exSource(Source):
    id = "v2ex"
    name = "V2EX 热门"
    blurb = "V2EX 官方热门主题"
    accent = "#5c6b73"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        # 官方 API 要求带上应用名，一次请求拿完全部热门。
        payload = await request_json(client, HOT_URL, user_agent=APP_UA)
        return parse_v2ex(payload)


v2ex = V2exSource()
