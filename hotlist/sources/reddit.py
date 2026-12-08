from __future__ import annotations

import httpx

from hotlist.models import HotItem
from hotlist.sources.common import APP_UA, Source, SourceError, request_json
from hotlist.util import clean_text, clip, fmt_count, fmt_ts, html_to_text, http_url

HOT_URL = "https://www.reddit.com/r/popular/hot.json?limit=15&raw_json=1"
THIN = "这条 Reddit 帖子没有正文，讨论在原帖。"


def _reddit_host(url: str) -> bool:
    host = url.split("/")[2].lower()
    return host == "reddit.com" or host.endswith(".reddit.com")


def parse_reddit(payload: object) -> list[HotItem]:
    data = payload.get("data") if isinstance(payload, dict) else None
    rows = data.get("children") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise SourceError("Reddit 没有返回热帖。")

    items: list[HotItem] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        post = row.get("data") if isinstance(row.get("data"), dict) else None
        if post is None:
            continue
        title = clean_text(post.get("title"))
        post_id = clean_text(post.get("id"))
        permalink = clean_text(post.get("permalink"))
        if not title or not post_id or not permalink.startswith("/"):
            continue
        discussion = "https://www.reddit.com" + permalink
        external = http_url(post.get("url"))
        if external and not _reddit_host(external):
            url = external
            discuss_url = discussion
        else:
            url = discussion
            discuss_url = None
        body = html_to_text(post.get("selftext_html") or "") or clean_text(post.get("selftext"))
        heat_bits = [
            bit
            for bit in (
                fmt_count(post.get("score"), "分"),
                fmt_count(post.get("num_comments"), "评论"),
            )
            if bit
        ]
        subreddit = clean_text(post.get("subreddit"))
        items.append(
            HotItem(
                id=post_id,
                rank=len(items) + 1,
                title=title,
                url=url,
                discuss_url=discuss_url,
                heat=" · ".join(heat_bits) or None,
                summary=clip(body.replace("\n", " "), 90) if body else None,
                content=clip(body, 2000) if body else None,
                category=f"r/{subreddit}" if subreddit else None,
                author=clean_text(post.get("author")) or None,
                time=fmt_ts(post.get("created_utc")),
                thin=not body,
                thin_reason=None if body else THIN,
            )
        )
        if len(items) >= 10:
            break
    return items


class RedditSource(Source):
    id = "reddit"
    name = "Reddit 热帖"
    blurb = "Reddit r/popular 热帖"
    accent = "#ff4500"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        payload = await request_json(
            client,
            HOT_URL,
            user_agent=APP_UA,
            accept_language="en-US,en;q=0.9",
        )
        return parse_reddit(payload)


reddit = RedditSource()
