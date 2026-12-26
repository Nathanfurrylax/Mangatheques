#!/usr/bin/env python3
"""Send a Discord alert when the Manga-News feed mentions a followed series."""

from __future__ import annotations

import html
import os
import re
import sys
import unicodedata
from typing import Any
from urllib.parse import urlparse

import feedparser
import requests
from supabase import Client, create_client

REQUEST_TIMEOUT = 10
DEFAULT_FEED_URL = "https://www.manga-news.com/index.php/feed/news"
MAX_DISCORD_LENGTH = 2000
RELEASE_MARKERS = ("tome", "vol", "sortie", "parution", "nouveaute", "en librairie")


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"La variable d'environnement {name} est obligatoire.")
    return value


def normalize_text(value: str) -> str:
    plain_text = re.sub(r"<[^>]+>", " ", html.unescape(value))
    decomposed = unicodedata.normalize("NFKD", plain_text)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", without_accents.casefold()))


def valid_feed_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc)


def matching_series(entry: Any, series: list[dict[str, Any]]) -> dict[str, Any] | None:
    title = normalize_text(entry.get("title", ""))
    if not any(marker in title for marker in RELEASE_MARKERS):
        return None
    if "anime" in title or "episode" in title:
        return None
    searchable_text = normalize_text(f"{entry.get('title', '')} {entry.get('summary', '')}")
    matches = [
        item
        for item in series
        if len(normalize_text(item["title"])) >= 3
        and normalize_text(item["title"]) in searchable_text
    ]
    return max(matches, key=lambda item: len(normalize_text(item["title"])), default=None)


def load_ongoing_series(client: Client) -> list[dict[str, Any]]:
    response = (
        client.table("series")
        .select("id,title")
        .eq("status", "ongoing")
        .execute()
    )
    return response.data or []


def send_alert(webhook_url: str, title: str, item_url: str, series_title: str) -> None:
    content = f"**Nouvelle actualité Manga-News pour {series_title}**\n{title}\n{item_url}"
    response = requests.post(
        webhook_url,
        json={"content": content[:MAX_DISCORD_LENGTH], "allowed_mentions": {"parse": []}},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()


def main() -> int:
    supabase_url = require_env("SUPABASE_URL")
    service_key = require_env("SUPABASE_SERVICE_KEY")
    webhook_url = require_env("DISCORD_WEBHOOK_URL")
    feed_url = os.environ.get("MANGA_NEWS_RSS_URL") or DEFAULT_FEED_URL
    if not valid_feed_url(feed_url):
        raise ValueError("MANGA_NEWS_RSS_URL doit être une URL HTTPS valide.")

    client: Client = create_client(supabase_url, service_key)
    followed_series = load_ongoing_series(client)
    if not followed_series:
        print("Aucune série en cours à surveiller.")
        return 0

    response = requests.get(
        feed_url,
        headers={"User-Agent": "MangathequeReleaseChecker/1.0"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    feed = feedparser.parse(response.content)
    if feed.bozo and not feed.entries:
        raise RuntimeError(f"Le flux RSS est illisible: {feed.bozo_exception}")

    candidates: list[tuple[Any, dict[str, Any]]] = []
    for entry in feed.entries:
        item_url = entry.get("link")
        if not item_url or not item_url.startswith("https://"):
            continue
        series = matching_series(entry, followed_series)
        if series:
            candidates.append((entry, series))

    if not candidates:
        print("Aucune nouvelle actualité correspondant aux séries suivies.")
        return 0

    item_urls = list(dict.fromkeys(entry.link for entry, _ in candidates))
    sent_result = (
        client.table("release_alerts_sent")
        .select("item_url")
        .in_("item_url", item_urls)
        .execute()
    )
    already_sent = {row["item_url"] for row in sent_result.data or []}
    sent_count = 0

    for entry, series in candidates:
        item_url = entry.link
        if item_url in already_sent:
            continue

        title = html.unescape(entry.get("title", "Nouvelle actualité"))
        send_alert(webhook_url, title, item_url, series["title"])
        inserted = (
            client.table("release_alerts_sent")
            .insert(
                {
                    "item_url": item_url,
                    "series_id": series["id"],
                    "item_title": title,
                }
            )
            .execute()
        )
        if not inserted.data:
            raise RuntimeError(f"L'alerte {item_url} n'a pas été enregistrée dans Supabase.")
        already_sent.add(item_url)
        sent_count += 1
        print(f"Alerte envoyée: {series['title']} — {title}")

    print(f"{sent_count} alerte(s) envoyée(s).")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Erreur: {error}", file=sys.stderr)
        raise SystemExit(1) from error
