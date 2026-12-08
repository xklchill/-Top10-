from __future__ import annotations

import re

import httpx
from bs4 import BeautifulSoup

from hotlist.models import HotItem
from hotlist.sources.common import Source, SourceError, request_text
from hotlist.util import clean_text, clip

TRENDING_URL = "https://github.com/trending?since=daily"
REPO_HREF = re.compile(r"^/[^/]+/[^/]+$")
STARS_TODAY = re.compile(r"([\d,]+)\s+stars today")
THIN = "GitHub 趋势页上这条只有仓库名和链接，没有简介。"


def parse_github_trending(html: str) -> list[HotItem]:
    soup = BeautifulSoup(html or "", "html.parser")
    items: list[HotItem] = []
    for article in soup.select("article.Box-row"):
        link = article.select_one("h2 a")
        if link is None:
            continue
        href = (link.get("href") or "").strip()
        if not REPO_HREF.match(href):
            continue
        full_name = clean_text(link.get_text(" ", strip=True))
        title = full_name.replace(" ", "")
        if not title:
            continue
        description = ""
        paragraph = article.select_one("p")
        if paragraph is not None:
            description = clean_text(paragraph.get_text(" ", strip=True))
        language_node = article.select_one('[itemprop="programmingLanguage"]')
        language = clean_text(language_node.get_text()) if language_node else ""
        sponsored = any(str(node).strip() == "Sponsor" for node in article.find_all(string=True))
        stars_today = STARS_TODAY.search(article.get_text(" ", strip=True))
        star_link = article.select_one('a[href$="/stargazers"]')
        total = clean_text(star_link.get_text()) if star_link else ""
        extra_lines = []
        if description:
            extra_lines.append(description)
        if total:
            extra_lines.append(f"累计 {total} star")
        content = "\n".join(extra_lines)
        items.append(
            HotItem(
                id=href.strip("/"),
                rank=len(items) + 1,
                title=title,
                url=f"https://github.com{href}",
                heat=f"今日 {stars_today.group(1)} star" if stars_today else None,
                summary=clip(description, 110) if description else (f"累计 {total} star" if total else None),
                content=content or None,
                category=language or None,
                tag="赞助" if sponsored else None,
                thin=not description,
                thin_reason=None if description else THIN,
            )
        )
        if len(items) >= 10:
            break
    if not items:
        raise SourceError("GitHub Trending 页面结构变了，暂时无法解析。")
    return items


class GithubSource(Source):
    id = "github"
    name = "GitHub Trending"
    blurb = "GitHub 今日趋势"
    accent = "#24292f"

    async def fetch(self, client: httpx.AsyncClient) -> list[HotItem]:
        # 没有官方趋势 API。只请求一次公开页面，英文文案便于识别 “stars today”。
        html = await request_text(
            client,
            TRENDING_URL,
            accept_language="en-US,en;q=0.9",
        )
        return parse_github_trending(html)


github = GithubSource()
