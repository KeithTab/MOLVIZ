"""Read the creator's displayed playlist order from YouTube's public channel page."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen


CHANNELS = {"LuminousLab": 3, "BradyJohnston": 2}


def objects(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from objects(value)
    elif isinstance(node, list):
        for value in node:
            yield from objects(value)


def page_data(html):
    marker = re.search(r'(?:\bytInitialData|window\["ytInitialData"\])\s*=\s*', html)
    if not marker:
        raise ValueError("The page did not contain YouTube page data.")
    data, _ = json.JSONDecoder().raw_decode(html[marker.end():])
    return data


def displayed_playlists(html, channel, limit):
    data = page_data(html)
    metadata = data.get("metadata", {}).get("channelMetadataRenderer", {})
    handle = metadata.get("vanityChannelUrl", "")
    if "/@" in handle and handle.rstrip("/").split("/")[-1].casefold() != ("@" + channel).casefold():
        raise ValueError(f"Unexpected channel in playlist page: {handle}")
    tabs = data.get("contents", {}).get("twoColumnBrowseResultsRenderer", {}).get("tabs", [])
    selected = next((t["tabRenderer"] for t in tabs if t.get("tabRenderer", {}).get("selected")), {})
    url = selected.get("endpoint", {}).get("commandMetadata", {}).get("webCommandMetadata", {}).get("url", "")
    if url.split("?")[0].rstrip("/").split("/")[-1] != "playlists" and selected.get("title", "").casefold() != "playlists":
        raise ValueError("The response did not select the Playlists tab.")
    result = {}
    for obj in objects(selected.get("content")):
        row = obj.get("gridPlaylistRenderer") or obj.get("playlistRenderer")
        if row:
            key = row.get("playlistId", "")
            title = row.get("title", {})
            name = title.get("simpleText") or "".join(r.get("text", "") for r in title.get("runs", []))
        else:
            card = obj.get("lockupViewModel", {})
            if card.get("contentType") != "LOCKUP_CONTENT_TYPE_PLAYLIST":
                continue
            key = card.get("contentId", "")
            meta = card.get("metadata", {}).get("lockupMetadataViewModel", {})
            name = meta.get("title", {}).get("content", "")
        if name and re.fullmatch(r"[\w-]+", key):
            result.setdefault(key, name)
    if len(result) < limit:
        raise ValueError(f"Found {len(result)} complete playlist cards, expected at least {limit}.")
    return [
        {"position": i, "title": title, "url": f"https://www.youtube.com/playlist?list={key}"}
        for i, (key, title) in enumerate(list(result.items())[:limit], 1)
    ]


def playlist_videos(html):
    data = page_data(html)
    for obj in objects(data.get("contents")):
        if "playlistVideoListRenderer" not in obj:
            continue
        items = obj["playlistVideoListRenderer"].get("contents", [])
        videos = []
        for entry in items:
            row = entry.get("playlistVideoRenderer")
            if row and row.get("videoId"):
                title = row.get("title", {})
                name = title.get("simpleText") or "".join(r.get("text", "") for r in title.get("runs", []))
                videos.append({"title": name, "url": "https://www.youtube.com/watch?v=" + row["videoId"]})
        return {"videos": videos, "has_more": any("continuationItemRenderer" in e for e in items)}
    # Current desktop pages place ordered video cards directly in the selected tab.
    tabs = data.get("contents", {}).get("twoColumnBrowseResultsRenderer", {}).get("tabs", [])
    for tab in tabs:
        selected = tab.get("tabRenderer", {})
        if not selected.get("selected"):
            continue
        sections = selected.get("content", {}).get("sectionListRenderer", {}).get("contents", [])
        videos, more = [], False
        for section in sections:
            more |= "continuationItemRenderer" in section
            for item in section.get("itemSectionRenderer", {}).get("contents", []):
                more |= "continuationItemRenderer" in item
                card = item.get("lockupViewModel", {})
                command = card.get("rendererContext", {}).get("commandContext", {}).get("onTap", {})
                watch = command.get("innertubeCommand", {}).get("watchEndpoint", {})
                if card.get("contentType") != "LOCKUP_CONTENT_TYPE_VIDEO" or not watch.get("playlistId"):
                    continue
                if watch.get("videoId") != card.get("contentId"):
                    raise ValueError("Playlist card has inconsistent video identifiers.")
                canonical = data.get("microformat", {}).get("microformatDataRenderer", {}).get("urlCanonical", "")
                if canonical and parse_qs(urlsplit(canonical).query).get("list") != [watch["playlistId"]]:
                    continue
                title = card["metadata"]["lockupMetadataViewModel"]["title"]["content"]
                videos.append({"title": title, "url": "https://www.youtube.com/watch?v=" + card["contentId"]})
        if videos:
            return {"videos": videos, "has_more": more}
    raise ValueError("The playlist page did not contain a video list.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html-dir", type=Path, help="Use saved LuminousLab.html and BradyJohnston.html pages")
    args = parser.parse_args()

    def read_page(url, filename):
        if args.html_dir:
            return (args.html_dir / (filename + ".html")).read_text(encoding="utf8")
        req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"})
        with urlopen(req, timeout=15) as response:
            return response.read().decode("utf8")

    report = {}
    ok = True
    for channel, count in CHANNELS.items():
        url = f"https://www.youtube.com/@{channel}/playlists"
        try:
            lists = displayed_playlists(read_page(url + "?hl=en", channel), channel, count)
            report[channel] = {"page": url, "playlists": lists}
            for item in lists:
                link = item["url"]
                try:
                    item.update(playlist_videos(read_page(link, link.split("list=")[1])))
                except (OSError, ValueError) as error:
                    item["error"] = str(error)
                    ok = False
        except (OSError, ValueError) as error:
            report[channel] = {"page": url, "error": str(error)}
            ok = False
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
