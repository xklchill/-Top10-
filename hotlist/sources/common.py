from __future__ import annotations

import json
from typing import Any

import httpx

from hotlist.models import DetailResult, HotItem

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
APP_UA = "JinreHotlist/1.0 (personal local hotlist; educational)"


class SourceError(Exception):
    """可直接展示给用户的、某个来源自己的失败。"""


class Source:
    id: str
    name: str
    blurb: str
    accent: str

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        raise NotImplementedError

    async def enrich(self, client: httpx.AsyncClient, item_id: str) -> DetailResult:
        return DetailResult(ok=True)


def open_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(12.0, connect=5.0),
        follow_redirects=True,
        headers={"User-Agent": BROWSER_UA},
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
    )


async def request_json(
    client: httpx.AsyncClient,
    url: str,
    *,
    referer: str | None = None,
    user_agent: str | None = None,
    method: str = "GET",
    json_body: dict | None = None,
    accept_language: str | None = None,
    origin: str | None = None,
) -> Any:
    headers: dict[str, str] = {"Accept": "application/json, text/plain, */*"}
    if referer:
        headers["Referer"] = referer
    if user_agent:
        headers["User-Agent"] = user_agent
    if accept_language:
        headers["Accept-Language"] = accept_language
    if origin:
        headers["Origin"] = origin
    if method == "POST":
        headers["Content-Type"] = "application/json"
        response = await client.post(url, headers=headers, json=json_body)
    else:
        response = await client.get(url, headers=headers)
    response.raise_for_status()
    try:
        return response.json()
    except json.JSONDecodeError as exc:
        raise SourceError("返回内容不是 JSON。") from exc


async def request_text(
    client: httpx.AsyncClient,
    url: str,
    *,
    referer: str | None = None,
    user_agent: str | None = None,
    accept_language: str | None = None,
) -> str:
    headers = {"Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"}
    if referer:
        headers["Referer"] = referer
    if user_agent:
        headers["User-Agent"] = user_agent
    if accept_language:
        headers["Accept-Language"] = accept_language
    response = await client.get(url, headers=headers)
    response.raise_for_status()
    return response.text
