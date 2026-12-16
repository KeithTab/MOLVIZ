"""Rebuild the ordered inventory from playlist and watch-page metadata."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from molviz.mining.lesson_metadata import html_listing

PLAYLISTS = ("PLQyfz7398elUYMdeaSYVAcXffzlSIzuSw", "PLQyfz7398elUxrY_5NbqvN0ve7hqlz_mW")


def inventory(html_dir=None):
    report = []
    for key in PLAYLISTS:
        url = "https://www.youtube.com/playlist?list=" + key
        playlist = html_listing(key, url, html_dir)
        if not playlist["complete"]:
            raise ValueError(f"Incomplete playlist or watch-page metadata for {key}")
        entries = []
        for lesson in playlist["videos"]:
            row = {
                field: lesson[field] for field in ("position", "title", "url", "author")
            }
            row["chapters"] = [
                dict(seconds=c["start_time"], title=c["title"])
                for c in lesson["chapters"]
            ]
            row["description_sha256"] = hashlib.sha256(
                lesson["description"].encode()
            ).hexdigest()
            entries.append(row)
        report.append(
            dict(
                id=key,
                title=playlist["title"],
                url=url,
                reported_count=playlist["reported_count"],
                complete=True,
                entries=entries,
            )
        )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--html-dir",
        type=Path,
        help="Optional directory of playlist-ID and video-ID HTML files",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(
        json.dumps(inventory(args.html_dir), indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
    )
