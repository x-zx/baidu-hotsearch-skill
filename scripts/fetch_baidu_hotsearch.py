#!/usr/bin/env python3
"""
Fetch Baidu realtime hot search board and output JSON.

Default source:
    https://top.baidu.com/board?tab=realtime

By default each item only includes title and description. Use --full to emit
all normalized fields.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_URL = "https://top.baidu.com/board?tab=realtime"


class CommentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.comments: list[str] = []

    def handle_comment(self, data: str) -> None:
        self.comments.append(data)


def fetch_html(url: str, timeout: float) -> str:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/126.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://top.baidu.com/",
    }
    request = Request(url, headers=headers)

    try:
        with urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")
    except HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code}: {exc.reason}") from exc
    except URLError as exc:
        raise RuntimeError(f"request failed: {exc.reason}") from exc


def parse_s_data(html: str) -> dict[str, Any]:
    parser = CommentParser()
    parser.feed(html)

    for comment in parser.comments:
        data = comment.strip()
        if data.startswith("s-data:"):
            return json.loads(data.removeprefix("s-data:"))

    match = re.search(r"<!--\s*s-data:(\{.*?\})\s*-->", html, flags=re.S)
    if match:
        return json.loads(match.group(1))

    raise ValueError("could not find Baidu s-data block")


def extract_hot_list(payload: dict[str, Any]) -> list[dict[str, Any]]:
    cards = payload.get("data", {}).get("cards", [])
    for card in cards:
        if card.get("component") == "hotList" and isinstance(card.get("content"), list):
            return card["content"]

    for card in cards:
        content = card.get("content")
        if isinstance(content, list) and content and "hotScore" in content[0]:
            return content

    raise ValueError("could not find hotList content in s-data")


def parse_score(value: Any) -> int | None:
    if value is None:
        return None
    digits = re.sub(r"\D+", "", str(value))
    return int(digits) if digits else None


def normalize_item(item: dict[str, Any], position: int) -> dict[str, Any]:
    title = item.get("word") or item.get("query") or ""
    return {
        "rank": position,
        "title": title,
        "query": item.get("query") or title,
        "hot_score": parse_score(item.get("hotScore")),
        "hot_score_text": str(item.get("hotScore", "")),
        "hot_change": item.get("hotChange") or "",
        "hot_tag": item.get("hotTag") or "",
        "description": item.get("desc") or "",
        "url": item.get("url") or item.get("rawUrl") or "",
        "app_url": item.get("appUrl") or "",
        "image": item.get("img") or "",
        "is_top": bool(item.get("isTop")),
        "source_index": item.get("index"),
    }


def parse_from_s_data(html: str) -> list[dict[str, Any]]:
    payload = parse_s_data(html)
    hot_list = extract_hot_list(payload)
    return [normalize_item(item, idx) for idx, item in enumerate(hot_list, start=1)]


def parse_from_html_fallback(html: str) -> list[dict[str, Any]]:
    blocks = re.findall(
        r'<div class="category-wrap_[^"]*.*?</div>\s*</div>\s*</div>',
        html,
        flags=re.S,
    )
    items: list[dict[str, Any]] = []
    for block in blocks:
        title_match = re.search(r'<div class="c-single-text-ellipsis">\s*(.*?)\s*</div>', block, re.S)
        score_match = re.search(r'<div class="hot-index_[^"]*">\s*(.*?)\s*</div>', block, re.S)
        url_match = re.search(r'<a[^>]+href="([^"]+)"[^>]+class="title_', block, re.S)
        if not title_match:
            continue

        title = unescape(re.sub(r"<.*?>", "", title_match.group(1))).strip()
        score_text = unescape(re.sub(r"<.*?>", "", score_match.group(1))).strip() if score_match else ""
        url = unescape(url_match.group(1)).strip() if url_match else ""
        items.append(
            {
                "rank": len(items) + 1,
                "title": title,
                "query": title,
                "hot_score": parse_score(score_text),
                "hot_score_text": score_text,
                "hot_change": "",
                "hot_tag": "",
                "description": "",
                "url": url,
                "app_url": "",
                "image": "",
                "is_top": False,
                "source_index": None,
            }
        )

    if not items:
        raise ValueError("fallback HTML parser found no hot search items")
    return items


def slim_item(item: dict[str, Any]) -> dict[str, str]:
    return {
        "title": str(item.get("title") or ""),
        "description": str(item.get("description") or ""),
    }


def build_result(
    url: str,
    items: list[dict[str, Any]],
    limit: int | None,
    full: bool,
) -> dict[str, Any]:
    if limit is not None:
        items = items[:limit]

    output_items: list[dict[str, Any]]
    if full:
        output_items = items
    else:
        output_items = [slim_item(item) for item in items]

    return {
        "source": "baidu_top_realtime",
        "source_url": url,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "count": len(output_items),
        "items": output_items,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch Baidu realtime hot searches as JSON.")
    parser.add_argument("-u", "--url", default=DEFAULT_URL, help=f"board URL, default: {DEFAULT_URL}")
    parser.add_argument("-o", "--output", help="write JSON to this file instead of stdout")
    parser.add_argument("-l", "--limit", type=int, help="limit number of hot search items")
    parser.add_argument("--timeout", type=float, default=10.0, help="request timeout in seconds")
    parser.add_argument("--compact", action="store_true", help="emit compact JSON without indentation")
    parser.add_argument("--full", action="store_true", help="emit all normalized fields for each item")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    try:
        html = fetch_html(args.url, args.timeout)
        try:
            items = parse_from_s_data(html)
        except Exception:
            items = parse_from_html_fallback(html)
        result = build_result(args.url, items, args.limit, args.full)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    indent = None if args.compact else 2
    output = json.dumps(result, ensure_ascii=False, indent=indent)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as file:
            file.write(output)
            file.write("\n")
    else:
        print(output)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
