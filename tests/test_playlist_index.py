import json

import pytest

from mining.playlist_index import displayed_playlists, playlist_videos


def test_playlist_positions_come_from_the_selected_tab():
    old = {"gridPlaylistRenderer": {"playlistId": "PLold", "title": {"runs": [{"text": "First"}]}}}
    new = {"lockupViewModel": {"contentType": "LOCKUP_CONTENT_TYPE_PLAYLIST", "contentId": "PLnew",
                               "metadata": {"lockupMetadataViewModel": {"title": {"content": "Second"}}}}}
    inactive = {"tabRenderer": {"title": "Home", "content": new}}
    active = {"tabRenderer": {"title": "Playlists", "selected": True, "content": [old, new, old]}}
    data = {"contents": {"twoColumnBrowseResultsRenderer": {"tabs": [inactive, active]}}}
    html = "<script>var ytInitialData = " + json.dumps(data) + ";</script>"
    result = displayed_playlists(html, "BradyJohnston", 2)
    assert [row["title"] for row in result] == ["First", "Second"]
    with pytest.raises(ValueError, match="expected at least 3"):
        displayed_playlists(html, "LuminousLab", 3)
    with pytest.raises(ValueError):
        displayed_playlists("<html>Consent required</html>", "LuminousLab", 3)


def test_playlist_members_are_separate_from_page_recommendations():
    video = {"playlistVideoRenderer": {"videoId": "example", "title": {"runs": [{"text": "Project"}]}}}
    listing = {"playlistVideoListRenderer": {"contents": [video, {"continuationItemRenderer": {}}]}}
    data = {"contents": [listing], "sidebar": {"playlistVideoRenderer": {"videoId": "unrelated"}}}
    result = playlist_videos("var ytInitialData = " + json.dumps(data))
    assert result == {
        "videos": [{"title": "Project", "url": "https://www.youtube.com/watch?v=example"}],
        "has_more": True,
    }


def test_modern_video_cards_use_the_selected_playlist_endpoint():
    def card(video_id, playlist):
        return {"lockupViewModel": {
            "contentType": "LOCKUP_CONTENT_TYPE_VIDEO", "contentId": video_id,
            "metadata": {"lockupMetadataViewModel": {"title": {"content": video_id}}},
            "rendererContext": {"commandContext": {"onTap": {"innertubeCommand": {
                "watchEndpoint": {"playlistId": playlist, "videoId": video_id}}}}}}}

    def tab(selected, entries):
        section = {"itemSectionRenderer": {"contents": entries}}
        return {"tabRenderer": {"selected": selected, "content": {"sectionListRenderer": {"contents": [section]}}}}

    tabs = [tab(False, [card("off", "PL1")]),
            tab(True, [card("second", "PL1"), card("other", "PL2"), card("first", "PL1"),
                       {"continuationItemRenderer": {}}])]
    data = {"contents": {"twoColumnBrowseResultsRenderer": {"tabs": tabs}},
            "microformat": {"microformatDataRenderer": {"urlCanonical": "https://www.youtube.com/playlist?list=PL1"}}}
    result = playlist_videos("var ytInitialData = " + json.dumps(data))
    assert [row["title"] for row in result["videos"]] == ["second", "first"]
    assert result["has_more"]
