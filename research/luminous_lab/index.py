"""Extract ordered lesson text from the supplied playlists without downloading media."""

import argparse
import concurrent.futures
import json
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from molviz.mining.lesson_metadata import chapters_from_text, html_listing

LINKS = [
    "https://www.youtube.com/watch?v=0W27KXKhjqQ&list=PLfj1PQIVob0VAbATkr6uWBi96bHUA1KU8",
    "https://www.youtube.com/watch?v=DzZIqrVMNIk&list=PLfj1PQIVob0X0abyWkup1SY5eC-sgaTQL",
    "https://www.youtube.com/watch?v=DzZIqrVMNIk&list=PLfj1PQIVob0W_xGxBEbmDg5Pib8VTcgLG",
]


def info_listing(key, data):
    if data.get("id") != key or data.get("_type") != "playlist":
        raise ValueError("Expected full JSON metadata for this playlist ID")
    rows = []
    complete = bool(data.get("entries"))
    for i, entry in enumerate(data.get("entries") or [], 1):
        if not entry or not entry.get("id"):
            rows.append({"position": i, "error": "Unavailable entry"})
            complete = False
            continue
        description = entry.get("description")
        if description is None or entry.get("_type") in ("url", "url_transparent"):
            complete = False
        rows.append({"position": entry.get("playlist_index") or i, "title": entry.get("title"),
                     "url": "https://www.youtube.com/watch?v=" + entry["id"],
                     "author": entry.get("uploader"), "description": description,
                     "chapters": entry.get("chapters") or chapters_from_text(description or "")})
    count = data.get("playlist_count")
    return {"title": data.get("title"), "videos": rows,
            "complete": complete and (count is None or count == len(rows))}


def index(link, info_dir=None, html_dir=None):
    key = parse_qs(urlsplit(link).query)["list"][0]
    url = "https://www.youtube.com/playlist?list=" + key
    report = {"playlist_id": key, "url": url, "supplied_link": link}
    try:
        if html_dir:
            return {**report, **html_listing(key, url, html_dir)}
        if info_dir:
            info = json.loads((info_dir / (key + ".json")).read_text(encoding="utf8"))
            return {**report, **info_listing(key, info)}
        try:
            import yt_dlp
        except ImportError:
            return {**report, **html_listing(key, url)}
        options = {"quiet": True, "skip_download": True, "ignoreerrors": True,
                   "socket_timeout": 15, "retries": 1, "extractor_retries": 1}
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=False)
        except yt_dlp.utils.DownloadError as error:
            raise ValueError(str(error)) from error
        return {**report, **info_listing(key, info or {})}
    except (OSError, ValueError) as error:
        return {**report, "complete": False, "error": str(error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--info-dir", type=Path,
                        help="Read full yt-dlp playlist JSON named PLAYLIST_ID.json")
    inputs.add_argument("--html-dir", type=Path, help="Read playlist and watch pages saved as ID.html")
    args = parser.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        reports = list(executor.map(lambda link: index(link, args.info_dir, args.html_dir), LINKS))
    print(json.dumps(reports, indent=2, ensure_ascii=False))
    return 0 if all(row["complete"] for row in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
