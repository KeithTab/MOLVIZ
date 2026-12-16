"""Read ordered lesson metadata from public YouTube playlist and watch pages."""

import json
import re
import time
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

from .playlist_index import objects, page_data, playlist_videos


def read_page(url):
    req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=20) as response:
                return response.read().decode("utf-8")
        except OSError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def chapters_from_text(description):
    chapters = []
    for line in description.splitlines():
        m = re.match(r"^\s*(\d{1,3}:\d\d(?::\d\d)?)\s+[-–]?\s*(\S.*)$", line)
        if m:
            seconds = 0
            for part in m[1].split(":"):
                seconds = seconds * 60 + int(part)
            chapters.append({"start_time": seconds, "title": m[2]})
    return sorted(chapters, key=lambda c: c["start_time"])


def lesson(url, html_dir=None):
    video_id = parse_qs(urlsplit(url).query)["v"][0]
    html = (
        (html_dir / (video_id + ".html")).read_text(encoding="utf8")
        if html_dir
        else read_page(url)
    )
    match = re.search(r"\bytInitialPlayerResponse\s*=\s*", html)
    if not match:
        raise ValueError("Missing video metadata")
    player, _ = json.JSONDecoder().raw_decode(html[match.end() :])
    details = player.get("videoDetails", {})
    if details.get("videoId") != parse_qs(urlsplit(url).query)["v"][0]:
        raise ValueError("Unexpected video response")
    description = details.get("shortDescription", "")
    return {
        "author": details.get("author"),
        "description": description,
        "chapters": chapters_from_text(description),
    }


def html_listing(key, url, html_dir=None):
    html = (
        (html_dir / (key + ".html")).read_text(encoding="utf8")
        if html_dir
        else read_page(url + "&hl=en")
    )
    data = page_data(html)
    canonical = (
        data.get("microformat", {})
        .get("microformatDataRenderer", {})
        .get("urlCanonical", "")
    )
    sidebar_ids = {v.get("playlistId") for v in objects(data.get("sidebar"))}
    if (
        key not in parse_qs(urlsplit(canonical).query).get("list", [])
        and key not in sidebar_ids
    ):
        raise ValueError("Playlist identity unavailable or mismatched")
    listing = playlist_videos(html)
    missing = []
    for position, row in enumerate(listing["videos"], 1):
        row["position"] = position
        try:
            row.update(lesson(row["url"], html_dir))
        except (OSError, ValueError) as error:
            row["error"] = str(error)
            missing.append(position)
    title = data.get("metadata", {}).get("playlistMetadataRenderer", {}).get("title")
    count = None
    for node in objects(data.get("header")):
        match = re.fullmatch(r"([\d,]+) videos?", str(node.get("content", "")))
        if match:
            count = int(match[1].replace(",", ""))
            break
    return {
        "title": title,
        "reported_count": count,
        **listing,
        "complete": bool(listing["videos"])
        and (count is None or count == len(listing["videos"]))
        and not listing["has_more"]
        and not missing,
    }
