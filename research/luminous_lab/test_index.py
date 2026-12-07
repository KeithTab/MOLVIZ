"""Offline parser checks using illustrative metadata."""

import json
from urllib.parse import parse_qs, urlsplit

import pytest

from research.luminous_lab.index import LINKS, chapters_from_text, index, info_listing


def test_matching_list_id_and_order(tmp_path):
    for i, url in enumerate(LINKS):
        query = parse_qs(urlsplit(url).query)
        key, seed = query["list"][0], query["v"][0]
        entry = {"id": seed, "title": "Shared introduction", "description": "00:00 Intro\n02:33 Camera"}
        info = {"id": key, "_type": "playlist", "title": f"List {i + 1}", "entries": [entry]}
        (tmp_path / (key + ".json")).write_text(json.dumps(info))
    rows = [index(link, tmp_path) for link in LINKS]
    assert all(row["complete"] for row in rows)
    assert len({row["playlist_id"] for row in rows}) == 3
    assert rows[1]["videos"] == rows[2]["videos"] and rows[1]["title"] != rows[2]["title"]
    assert rows[0]["videos"][0]["chapters"][1]["start_time"] == 153


def test_partial_and_mismatched_playlist():
    data = {"_type": "playlist", "id": "one", "entries": [None, {"id": "video", "_type": "url"}]}
    assert not info_listing("one", data)["complete"]
    with pytest.raises(ValueError):
        info_listing("two", data)
    assert chapters_from_text("01:03:06 - Compositing") == [{"start_time": 3786, "title": "Compositing"}]
