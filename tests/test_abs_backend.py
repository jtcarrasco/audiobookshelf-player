import json
import sys

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, call
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import abs_backend  # noqa: E402


def test_login_success_returns_parsed_body():
    fake_response_body = json.dumps({
        "user": {
            "id": "jtc",
            "username": "testuser",
            "token": "fake-token-abc123",
            "mediaProgress": [],
        },
        "userDefaultLibraryId": "lib_main",
        "serverSettings": {"version": "2.2.5"},
    }).encode("utf-8")

    fake_resp = MagicMock()
    fake_resp.read.return_value = fake_response_body
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    with patch("abs_backend.urlopen", return_value=fake_resp) as mock_open:
        result = abs_backend.login("http://localhost:13378", "testuser", "hunter2")

    assert result["user"]["token"] == "fake-token-abc123"
    assert result["userDefaultLibraryId"] == "lib_main"
    called_request = mock_open.call_args[0][0]
    assert called_request.full_url == "http://localhost:13378/login"
    sent_body = json.loads(called_request.data.decode("utf-8"))
    assert sent_body == {"username": "testuser", "password": "hunter2"}


def test_login_failure_raises_abs_auth_error():
    err = HTTPError(url="http://localhost:13378/login", code=401,
                     msg="Unauthorized", hdrs=None, fp=None)
    with patch("abs_backend.urlopen", side_effect=err):
        try:
            abs_backend.login("http://localhost:13378", "testuser", "wrong")
            assert False, "expected AbsAuthError"
        except abs_backend.AbsAuthError as e:
            assert "401" in str(e)


def test_list_library_items_returns_results_list():
    fake_body = json.dumps({
        "results": [
            {
                "id": "li_book1",
                "libraryId": "lib_main",
                "mediaType": "book",
                "media": {"metadata": {"title": "Neuromancer", "authorName": "William Gibson"}},
            },
            {
                "id": "li_pod1",
                "libraryId": "lib_main",
                "mediaType": "podcast",
                "media": {"metadata": {"title": "Some Podcast"}},
            },
        ],
        "total": 2,
    }).encode("utf-8")

    fake_resp = MagicMock()
    fake_resp.read.return_value = fake_body
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    with patch("abs_backend.urlopen", return_value=fake_resp) as mock_open:
        items = abs_backend.list_library_items(
            "http://localhost:13378", "fake-token-abc123", "lib_main")

    assert len(items) == 2
    assert items[0]["mediaType"] == "book"
    assert items[1]["mediaType"] == "podcast"
    called_request = mock_open.call_args[0][0]
    assert called_request.full_url == "http://localhost:13378/api/libraries/lib_main/items"
    assert called_request.get_header("Authorization") == "Bearer fake-token-abc123"


def test_list_all_items_merges_books_and_podcast_libraries():
    # list_all_items() does `items += list_library_items(...)`, an in-place
    # extend — feeding the mock the same list objects used in the assertion
    # below would let that mutate the "expected" value out from under it, so
    # each side gets its own fresh literal.
    with patch(
        "abs_backend.list_library_items",
        side_effect=[
            [{"id": "li_book1", "mediaType": "book"}],
            [{"id": "li_pod1", "mediaType": "podcast"}],
        ],
    ) as mock_list:
        items = abs_backend.list_all_items(
            "http://localhost:13378", "fake-token-abc123", "lib_books", "lib_podcasts")

    assert items == [
        {"id": "li_book1", "mediaType": "book"},
        {"id": "li_pod1", "mediaType": "podcast"},
    ]
    assert mock_list.call_args_list == [
        call("http://localhost:13378", "fake-token-abc123", "lib_books"),
        call("http://localhost:13378", "fake-token-abc123", "lib_podcasts"),
    ]


def test_get_progress_returns_dict_when_present():
    fake_body = json.dumps({
        "id": "li_book1", "currentTime": 632.5, "duration": 1454.1,
        "progress": 0.435, "isFinished": False,
    }).encode("utf-8")
    fake_resp = MagicMock()
    fake_resp.read.return_value = fake_body
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    with patch("abs_backend.urlopen", return_value=fake_resp):
        progress = abs_backend.get_progress(
            "http://localhost:13378", "fake-token-abc123", "li_book1")

    assert progress["currentTime"] == 632.5


def test_get_progress_returns_none_on_404():
    err = HTTPError(url="x", code=404, msg="Not Found", hdrs=None, fp=None)
    with patch("abs_backend.urlopen", side_effect=err):
        progress = abs_backend.get_progress(
            "http://localhost:13378", "fake-token-abc123", "li_never_played")
    assert progress is None


def test_start_playback_posts_to_play_endpoint_and_returns_session():
    fake_body = json.dumps({
        "id": "play_c786zm3qtjz6bd5q3n",
        "libraryItemId": "li_8gch9ve09orgn4fdz8",
        "duration": 33854.905,
        "chapters": [{"id": 0, "start": 0, "end": 100, "title": "Ch 1"}],
        "audioTracks": [
            {"index": 1, "contentUrl": "/s/item/li_8gch9ve09orgn4fdz8/Wizards First Rule 01.mp3",
             "mimeType": "audio/mpeg"},
        ],
    }).encode("utf-8")
    fake_resp = MagicMock()
    fake_resp.read.return_value = fake_body
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    with patch("abs_backend.urlopen", return_value=fake_resp) as mock_open:
        session = abs_backend.start_playback(
            "http://localhost:13378", "fake-token-abc123", "li_8gch9ve09orgn4fdz8")

    assert session["libraryItemId"] == "li_8gch9ve09orgn4fdz8"
    called_request = mock_open.call_args[0][0]
    assert called_request.full_url == "http://localhost:13378/api/items/li_8gch9ve09orgn4fdz8/play"
    assert called_request.get_method() == "POST"
    assert called_request.get_header("Authorization") == "Bearer fake-token-abc123"
    sent = json.loads(called_request.data.decode("utf-8"))
    assert "supportedMimeTypes" in sent


def test_start_playback_with_episode_id_hits_episode_play_path():
    fake_resp = MagicMock()
    fake_resp.read.return_value = b"{}"
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    with patch("abs_backend.urlopen", return_value=fake_resp) as mock_open:
        abs_backend.start_playback(
            "http://localhost:13378", "fake-token", "li_bufnnmp4y5o2gbbxfm",
            "ep_lh6ko39pumnrma3dhv")

    called_request = mock_open.call_args[0][0]
    assert called_request.full_url == (
        "http://localhost:13378/api/items/li_bufnnmp4y5o2gbbxfm/play/ep_lh6ko39pumnrma3dhv")


def test_start_playback_failure_raises_abs_auth_error():
    err = HTTPError(url="x", code=401, msg="Unauthorized", hdrs=None, fp=None)
    with patch("abs_backend.urlopen", side_effect=err):
        try:
            abs_backend.start_playback("http://localhost:13378", "fake-token", "li_x")
            assert False, "expected AbsAuthError"
        except abs_backend.AbsAuthError as e:
            assert "401" in str(e)


def test_resolve_stream_url_encodes_spaces_and_has_no_token():
    url = abs_backend.resolve_stream_url(
        "http://localhost:13378",
        "/s/item/li_8gch9ve09orgn4fdz8/Terry Goodkind - SOT Bk01 - Wizards First Rule 01.mp3")

    assert url.startswith("http://localhost:13378/s/item/li_8gch9ve09orgn4fdz8/")
    assert " " not in url  # spaces must be percent-encoded for mpv/libcurl to fetch reliably
    assert "token" not in url  # the token travels as a header (stream_headers)


def test_resolve_stream_url_preserves_query_and_stays_on_server():
    url = abs_backend.resolve_stream_url(
        "http://localhost:13378", "https://evil.example/s/item/li_x/file.mp3?ino=123")
    assert url == "http://localhost:13378/s/item/li_x/file.mp3?ino=123"


def test_stream_headers_carry_the_token():
    assert abs_backend.stream_headers("tok") == ["Authorization: Bearer tok"]


def test_update_progress_sends_correct_body():
    fake_resp = MagicMock()
    fake_resp.read.return_value = b"{}"
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    with patch("abs_backend.urlopen", return_value=fake_resp) as mock_open:
        abs_backend.update_progress(
            "http://localhost:13378", "fake-token-abc123", "li_book1",
            current_time=700.0, duration=1454.1, is_finished=False)

    called_request = mock_open.call_args[0][0]
    assert called_request.full_url == "http://localhost:13378/api/me/progress/li_book1"
    assert called_request.get_method() == "PATCH"
    sent = json.loads(called_request.data.decode("utf-8"))
    assert sent["currentTime"] == 700.0
    assert sent["duration"] == 1454.1
    # isFinished is omitted unless finishing: ABS treats isFinished: false as
    # "mark unfinished" (resets position) and skips the progress update.
    assert "isFinished" not in sent
    assert 0.0 <= sent["progress"] <= 1.0


def test_store_token_calls_secret_tool_store():
    with patch("abs_backend.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        abs_backend.store_token("fake-token-abc123")

    args = mock_run.call_args[0][0]
    assert args[:2] == ["secret-tool", "store"]
    assert "service" in args and "abs-plugin" in args
    sent_input = mock_run.call_args[1]["input"]
    assert sent_input == b"fake-token-abc123"


def test_load_token_returns_stripped_output():
    completed = MagicMock(returncode=0, stdout=b"fake-token-abc123\n")
    with patch("abs_backend.subprocess.run", return_value=completed):
        token = abs_backend.load_token()
    assert token == "fake-token-abc123"


def test_load_token_returns_none_when_not_found():
    completed = MagicMock(returncode=1, stdout=b"")
    with patch("abs_backend.subprocess.run", return_value=completed):
        token = abs_backend.load_token()
    assert token is None


import tempfile
import os


def test_check_new_episodes_returns_empty_on_first_run_but_seeds_state():
    fake_items = [
        {"id": "ep1", "mediaType": "podcast", "media": {"metadata": {"title": "Ep 1"}}},
        {"id": "ep2", "mediaType": "podcast", "media": {"metadata": {"title": "Ep 2"}}},
    ]
    with tempfile.TemporaryDirectory() as tmp:
        state_path = os.path.join(tmp, "seen.json")
        with patch("abs_backend.list_library_items", return_value=fake_items):
            new_eps = abs_backend.check_new_episodes(
                "http://localhost:13378", "fake-token", "lib_pod", state_path)
        assert new_eps == []  # first run seeds state, doesn't notify on everything
        with open(state_path) as f:
            seen = json.load(f)
        assert set(seen) == {"ep1", "ep2"}


def test_check_new_episodes_returns_only_genuinely_new_items():
    with tempfile.TemporaryDirectory() as tmp:
        state_path = os.path.join(tmp, "seen.json")
        with open(state_path, "w") as f:
            json.dump(["ep1"], f)

        fake_items = [
            {"id": "ep1", "mediaType": "podcast", "media": {"metadata": {"title": "Ep 1"}}},
            {"id": "ep2", "mediaType": "podcast", "media": {"metadata": {"title": "Ep 2 NEW"}}},
        ]
        with patch("abs_backend.list_library_items", return_value=fake_items):
            new_eps = abs_backend.check_new_episodes(
                "http://localhost:13378", "fake-token", "lib_pod", state_path)

        assert len(new_eps) == 1
        assert new_eps[0]["id"] == "ep2"


def test_is_mpv_installed_true_when_shutil_finds_it():
    with patch("abs_backend.shutil.which", return_value="/usr/bin/mpv"):
        assert abs_backend.is_mpv_installed() is True


def test_is_mpv_installed_false_when_missing():
    with patch("abs_backend.shutil.which", return_value=None):
        assert abs_backend.is_mpv_installed() is False


def test_queue_pending_progress_appends_to_disk(tmp_path, monkeypatch):
    queue_path = tmp_path / "pending-progress.json"
    monkeypatch.setattr(abs_backend, "PENDING_PROGRESS_PATH", str(queue_path))

    abs_backend.queue_pending_progress("li_book1", 700.0, 1454.1, False)

    saved = json.loads(queue_path.read_text())
    assert saved[0].pop("queued_at") > 0
    assert saved == [{"item_id": "li_book1", "current_time": 700.0,
                       "duration": 1454.1, "is_finished": False}]


def test_queue_pending_progress_replaces_same_item(tmp_path, monkeypatch):
    queue_path = tmp_path / "pending-progress.json"
    monkeypatch.setattr(abs_backend, "PENDING_PROGRESS_PATH", str(queue_path))

    abs_backend.queue_pending_progress("li_book1", 100.0, 1454.1, False)
    abs_backend.queue_pending_progress("li_book1", 200.0, 1454.1, False)

    saved = json.loads(queue_path.read_text())
    assert len(saved) == 1
    assert saved[0]["current_time"] == 200.0


def test_flush_pending_progress_sends_each_and_clears_queue_on_success(tmp_path, monkeypatch):
    queue_path = tmp_path / "pending-progress.json"
    queue_path.write_text(json.dumps([
        {"item_id": "li_book1", "current_time": 700.0, "duration": 1454.1, "is_finished": False},
    ]))
    monkeypatch.setattr(abs_backend, "PENDING_PROGRESS_PATH", str(queue_path))

    with patch("abs_backend.update_progress") as mock_update, \
         patch("abs_backend.get_progress", return_value=None):
        flushed = abs_backend.flush_pending_progress("http://localhost:13378", "fake-token")

    mock_update.assert_called_once_with(
        "http://localhost:13378", "fake-token", "li_book1",
        current_time=700.0, duration=1454.1, is_finished=False)
    assert flushed == 1
    assert json.loads(queue_path.read_text()) == []


def test_flush_pending_progress_keeps_queue_on_repeated_failure(tmp_path, monkeypatch):
    queue_path = tmp_path / "pending-progress.json"
    queue_path.write_text(json.dumps([
        {"item_id": "li_book1", "current_time": 700.0, "duration": 1454.1, "is_finished": False},
    ]))
    monkeypatch.setattr(abs_backend, "PENDING_PROGRESS_PATH", str(queue_path))

    with patch("abs_backend.update_progress", side_effect=abs_backend.AbsAuthError("offline")), \
         patch("abs_backend.get_progress", return_value=None):
        flushed = abs_backend.flush_pending_progress("http://localhost:13378", "fake-token")

    assert flushed == 0
    assert len(json.loads(queue_path.read_text())) == 1


def test_is_plugin_configured_true_when_config_json_exists(tmp_path, monkeypatch):
    fake_home = tmp_path
    (fake_home / ".config" / "audiobookshelf-plugin").mkdir(parents=True)
    (fake_home / ".config" / "audiobookshelf-plugin" / "config.json").write_text("{}")
    monkeypatch.setattr(os.path, "expanduser",
                         lambda p: p.replace("~", str(fake_home)))
    assert abs_backend.is_plugin_configured() is True


def test_is_plugin_configured_false_when_missing(tmp_path, monkeypatch):
    fake_home = tmp_path
    monkeypatch.setattr(os.path, "expanduser",
                         lambda p: p.replace("~", str(fake_home)))
    assert abs_backend.is_plugin_configured() is False


def test_sync_progress_queues_on_failure_instead_of_raising(monkeypatch):
    monkeypatch.setattr(abs_backend, "queue_pending_progress", MagicMock())
    with patch("abs_backend.update_progress", side_effect=abs_backend.AbsAuthError("offline")):
        # must not raise — a network blip mid-playback should never crash the sync call
        abs_backend.sync_progress("http://localhost:13378", "fake-token", "li_book1",
                                   current_time=700.0, duration=1454.1, is_finished=False)
    abs_backend.queue_pending_progress.assert_called_once_with("li_book1", 700.0, 1454.1, False)


def test_list_episodes_returns_trimmed_newest_first():
    payload = {"media": {"episodes": [
        {"id": "e1", "title": "Old", "publishedAt": 100, "audioFile": {"duration": 60.0}},
        {"id": "e2", "title": "New", "publishedAt": 200, "audioFile": {"duration": 90.0}},
    ]}}
    with patch.object(abs_backend, "_authed_get", return_value=payload) as get:
        episodes = abs_backend.list_episodes("http://abs", "tok", "pod1")
    get.assert_called_once_with("http://abs", "tok", "/api/items/pod1?expanded=1")
    assert [ep["id"] for ep in episodes] == ["e2", "e1"]
    assert episodes[0] == {"id": "e2", "title": "New", "publishedAt": 200, "duration": 90.0,
                           "description": ""}


def test_fetch_progress_index_keys_books_and_episodes():
    me = {"mediaProgress": [
        {"libraryItemId": "b1", "progress": 0.5, "isFinished": False},
        {"libraryItemId": "p1", "episodeId": "e1", "progress": 1, "isFinished": True},
    ]}
    with patch.object(abs_backend, "_authed_get", return_value=me):
        index = abs_backend.fetch_progress_index("http://abs", "tok")
    assert index == {"b1": {"progress": 0.5, "isFinished": False},
                     "p1/e1": {"progress": 1, "isFinished": True}}


def test_fetch_progress_index_derives_fraction_from_position():
    # ABS's stored progress can lag (0.0005 while currentTime says a third).
    me = {"mediaProgress": [{"libraryItemId": "b1", "progress": 0.0005,
                             "currentTime": 7080.0, "duration": 21240.0, "isFinished": False}]}
    with patch.object(abs_backend, "_authed_get", return_value=me):
        index = abs_backend.fetch_progress_index("http://abs", "tok")
    assert round(index["b1"]["progress"], 3) == 0.333


def test_annotate_items_counts_unplayed_episodes_and_attaches_book_progress():
    items = [
        {"id": "p1", "mediaType": "podcast", "media": {"numEpisodes": 5}},
        {"id": "p2", "mediaType": "podcast", "media": {"numEpisodes": 1}},
        {"id": "b1", "mediaType": "book", "media": {}},
    ]
    index = {"p1/e1": {}, "p1/e2": {}, "p2/e9": {}, "p2/e8": {},
             "b1": {"progress": 0.25, "isFinished": False}}
    abs_backend.annotate_items(items, index)
    assert items[0]["unplayedCount"] == 3
    assert items[1]["unplayedCount"] == 0  # stale records clamp at zero
    assert items[2]["userProgress"] == {"progress": 0.25, "isFinished": False}


def test_html_to_text_strips_tags_and_keeps_paragraph_breaks():
    html = "<p>First  line</p>\n<p><br /></p>\n<p>Producers: A &amp; B</p>"
    assert abs_backend.html_to_text(html) == "First line\n\nProducers: A & B"
    assert abs_backend.html_to_text("") == ""


def test_cover_url_resizes_without_token():
    url = abs_backend.cover_url("http://abs/", "item1")
    assert url == "http://abs/api/items/item1/cover?width=160&format=jpeg"


def test_server_ids_are_single_path_segments():
    assert abs_backend.cover_url("http://abs", "../x?y#z") == "http://abs/api/items/..%2Fx%3Fy%23z/cover?width=160&format=jpeg"
    assert abs_backend._progress_path("li_1/ep?2") == "li_1/ep%3F2"


def test_check_is_abs_rejects_non_http_addresses():
    with pytest.raises(abs_backend.AbsAuthError, match="http:// or https://"):
        abs_backend.check_is_abs("file:///etc")


def test_set_finished_patches_progress_key():
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["body"] = json.loads(request.data)
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b"{}"
        return response

    with patch.object(abs_backend, "urlopen", side_effect=fake_urlopen):
        abs_backend.set_finished("http://abs", "tok", "p1/e1", True)
    assert captured == {"url": "http://abs/api/me/progress/p1/e1", "method": "PATCH",
                        "body": {"isFinished": True}}


def test_pick_libraries_defaults_and_missing_types():
    libs = [{"id": "b1", "name": "Books", "mediaType": "book"},
            {"id": "b2", "name": "Kids", "mediaType": "book"}]
    assert abs_backend.pick_libraries(libs) == ("b1", "")
    assert abs_backend.pick_libraries(libs, "b2", "") == ("b2", "")
    assert abs_backend.pick_libraries(libs, "gone", "") == ("b1", "")


def test_list_all_items_skips_missing_library():
    with patch.object(abs_backend, "list_library_items", return_value=[{"id": "x"}]) as fetch:
        items = abs_backend.list_all_items("http://abs", "tok", "books", "")
    fetch.assert_called_once_with("http://abs", "tok", "books")
    assert items == [{"id": "x"}]


def test_check_new_episodes_without_podcast_library_returns_empty(tmp_path):
    with patch.object(abs_backend, "list_library_items") as fetch:
        assert abs_backend.check_new_episodes("http://abs", "tok", "", str(tmp_path / "s.json")) == []
    fetch.assert_not_called()


def test_disconnect_clears_token_and_config(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg = tmp_path / ".config" / "audiobookshelf-plugin"
    state = tmp_path / ".local" / "state" / "audiobookshelf-plugin"
    cfg.mkdir(parents=True); state.mkdir(parents=True)
    (cfg / "config.json").write_text("{}")
    with patch("abs_backend.subprocess.run") as run:
        abs_backend.disconnect()
    assert run.call_args[0][0][:2] == ["secret-tool", "clear"]
    assert not cfg.exists() and not state.exists()


def test_dms_copies_match_shared_sources():
    # dms/ ships copies of the shell-independent files; tools/sync-dms.sh keeps them in step.
    root = Path(__file__).resolve().parents[1]
    for rel in ["Player.qml", "MpvPlayer.qml", "PollTimer.qml", "Model.js", "scripts/abs_backend.py"]:
        assert (root / rel).read_bytes() == (root / "dms" / rel).read_bytes(), f"dms/{rel} is stale; run tools/sync-dms.sh"


def test_normalize_base_url_adds_scheme_and_trims_slash():
    assert abs_backend.normalize_base_url(" 10.0.0.5:13378/ ") == "http://10.0.0.5:13378"
    assert abs_backend.normalize_base_url("https://abs.example.com/") == "https://abs.example.com"


def test_check_is_abs_rejects_other_web_apps():
    resp = MagicMock()
    resp.__enter__.return_value.read.return_value = b"<html>dashboard</html>"
    with patch.object(abs_backend, "urlopen", return_value=resp):
        with pytest.raises(abs_backend.AbsAuthError, match="isn't an Audiobookshelf server"):
            abs_backend.check_is_abs("https://dash.example")
    ok = MagicMock()
    ok.__enter__.return_value.read.return_value = b'{"success": true}'
    with patch.object(abs_backend, "urlopen", return_value=ok):
        abs_backend.check_is_abs("http://abs.example")


def test_store_token_reports_missing_keyring():
    err = abs_backend.subprocess.CalledProcessError(1, ["secret-tool"])
    with patch("abs_backend.subprocess.run", side_effect=err):
        with pytest.raises(abs_backend.AbsAuthError, match="no system keyring"):
            abs_backend.store_token("tok")


def test_cache_cover_downloads_once(tmp_path, monkeypatch):
    monkeypatch.setattr(abs_backend, "COVER_CACHE_DIR", str(tmp_path))
    resp = MagicMock()
    resp.__enter__.return_value.read.return_value = b"\xff\xd8jpeg"
    with patch.object(abs_backend, "urlopen", return_value=resp) as fetch:
        first = abs_backend.cache_cover("http://abs", "tok", "item1")
        second = abs_backend.cache_cover("http://abs", "tok", "item1")
    assert first == second == str(tmp_path / "item1.jpg")
    assert (tmp_path / "item1.jpg").read_bytes() == b"\xff\xd8jpeg"
    assert fetch.call_count == 1
    request = fetch.call_args[0][0]
    assert "token" not in request.full_url and request.get_header("Authorization") == "Bearer tok"


def test_cache_cover_keeps_server_ids_inside_the_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(abs_backend, "COVER_CACHE_DIR", str(tmp_path))
    resp = MagicMock()
    resp.__enter__.return_value.read.return_value = b"jpeg"
    with patch.object(abs_backend, "urlopen", return_value=resp):
        path = abs_backend.cache_cover("http://abs", "tok", "../../evil")
    assert path == str(tmp_path / "evil.jpg")


class _EndlessResponse:
    """A response that never ends: every read returns a full chunk."""
    def __init__(self, headers=None):
        self.headers = headers or {}
        self.reads = 0

    def read(self, n=-1):
        self.reads += 1
        return b"x" * (n if n and n > 0 else 65536)


def test_read_limited_stops_an_endless_response():
    resp = _EndlessResponse()
    with pytest.raises(abs_backend.AbsAuthError, match="too large"):
        abs_backend.read_limited(resp, 256 * 1024)
    assert resp.reads <= 256 * 1024 // 65536 + 1


def test_read_limited_rejects_oversized_content_length_before_reading():
    resp = _EndlessResponse(headers={"Content-Length": str(50 * 1024 * 1024)})
    with pytest.raises(abs_backend.AbsAuthError, match="too large"):
        abs_backend.read_limited(resp, 1024 * 1024)
    assert resp.reads == 0


def test_read_limited_enforces_an_overall_deadline():
    with pytest.raises(abs_backend.AbsAuthError, match="too long"):
        abs_backend.read_limited(_EndlessResponse(), 10**12, deadline_s=0)


def test_read_limited_returns_a_normal_body():
    resp = MagicMock()
    resp.headers = {"Content-Length": "5"}
    resp.read.side_effect = [b"hello", b""]
    assert abs_backend.read_limited(resp, 1024) == b"hello"


def test_cache_cover_skips_oversized_covers(tmp_path, monkeypatch):
    monkeypatch.setattr(abs_backend, "COVER_CACHE_DIR", str(tmp_path))
    resp = MagicMock()
    resp.__enter__.return_value = _EndlessResponse()
    with patch.object(abs_backend, "urlopen", return_value=resp):
        assert abs_backend.cache_cover("http://abs", "tok", "item1") == ""
    assert not any(tmp_path.iterdir())


def _trickling_server():
    """A real HTTP server that sends one byte every 0.1 s for 10 s."""
    import http.server
    import threading
    import time as _time

    class Drip(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            try:
                for _ in range(100):
                    self.wfile.write(b"x")
                    self.wfile.flush()
                    _time.sleep(0.1)
            except OSError:
                pass

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Drip)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_deadline_holds_against_a_trickling_server():
    import time as _time
    from urllib.request import urlopen as real_urlopen
    server = _trickling_server()
    try:
        started = _time.monotonic()
        with real_urlopen(f"http://127.0.0.1:{server.server_address[1]}/", timeout=5) as response:
            with pytest.raises(abs_backend.AbsAuthError, match="too long"):
                abs_backend.read_limited(response, 10**6, deadline_s=0.5)
        assert _time.monotonic() - started < 2
    finally:
        server.shutdown()


def test_watchdog_interrupts_a_blocked_backend():
    import signal
    import time as _time
    started = _time.monotonic()
    try:
        with pytest.raises(abs_backend.BackendTimeout):
            abs_backend.install_watchdog(1)
            _time.sleep(5)
    finally:
        signal.alarm(0)
    assert _time.monotonic() - started < 3


# ---- Connecting, run through the real command line ---------------------------
class _FakeAbs:
    """Audiobookshelf stand-in. `good` is the only bearer token it accepts;
    `login_user` is the user object POST /login answers with."""

    def __init__(self, good, login_user=None):
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        fake = self
        self.paths = []

        class Handler(BaseHTTPRequestHandler):
            def _send(self, code, body):
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                fake.paths.append(self.path)
                if self.path == "/ping":
                    return self._send(200, {"success": True})
                if self.headers.get("Authorization") != f"Bearer {good}":
                    return self._send(401, {})
                self._send(200, {"libraries": [{"id": "b1", "name": "Books", "mediaType": "book"}]})

            def do_POST(self):
                fake.paths.append(self.path)
                self.rfile.read(int(self.headers["Content-Length"]))
                self._send(200, {"user": login_user or {}})

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def cli(tmp_path):
    """Run the backend as the UI does, with its own HOME and a file standing in
    for the keyring."""
    import os
    import subprocess
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    keyring = tmp_path / "keyring"
    tool = bin_dir / "secret-tool"
    tool.write_text(f'#!/bin/sh\ncase "$1" in\nstore) cat > "{keyring}";;\nlookup) cat "{keyring}";;\nesac\n')
    tool.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{bin_dir}:{os.environ['PATH']}"}

    def run(*args, stdin=""):
        result = subprocess.run([sys.executable, abs_backend.__file__, *args], input=stdin,
                                capture_output=True, text=True, env=env, timeout=20)
        return json.loads(result.stdout)

    run.keyring = keyring
    run.config = tmp_path / ".config" / "audiobookshelf-plugin" / "config.json"
    return run


@pytest.fixture
def fake_abs():
    servers = []

    def start(*args, **kwargs):
        servers.append(_FakeAbs(*args, **kwargs))
        return servers[-1]

    yield start
    for fake in servers:
        fake.server.shutdown()
        fake.server.server_close()


def test_connect_with_an_api_key(cli, fake_abs):
    abs_server = fake_abs("key-123")
    result = cli("login", abs_server.url, "", stdin=" key-123 \n")
    assert result["ok"] is True and result["libraryId"] == "b1"
    assert cli.keyring.read_text() == "key-123"
    assert "key-123" not in cli.config.read_text()
    assert "/login" not in abs_server.paths


def test_connect_with_a_rejected_api_key_saves_nothing(cli, fake_abs):
    result = cli("login", fake_abs("key-123").url, "", stdin="wrong-key\n")
    assert "rejected this API key" in result["error"]
    assert not cli.keyring.exists() and not cli.config.exists()


@pytest.mark.parametrize("key", ["", "two words", "k\u00e9y", "a\tb"])
def test_malformed_api_key_is_refused_without_echoing_it(cli, fake_abs, key):
    abs_server = fake_abs("key-123")
    result = cli("login", abs_server.url, "", stdin=key + "\n")
    assert "API key" in result["error"]
    assert not key or key not in result["error"]
    assert abs_server.paths == ["/ping"]


def test_password_login_still_works_on_v2(cli, fake_abs):
    abs_server = fake_abs("legacy", login_user={"token": "legacy", "accessToken": "short"})
    assert cli("login", abs_server.url, "me", stdin="pw\n")["ok"] is True
    assert cli.keyring.read_text() == "legacy"


def test_password_login_on_v3_asks_for_an_api_key(cli, fake_abs):
    abs_server = fake_abs("short", login_user={"accessToken": "short"})
    result = cli("login", abs_server.url, "me", stdin="pw\n")
    assert "needs an API key" in result["error"]
    assert not cli.keyring.exists() and not cli.config.exists()


@pytest.mark.parametrize("command", [
    ["list-items"], ["list-libraries"], ["list-episodes", "i1"], ["get-progress", "i1"]])
def test_rejected_saved_login_says_to_connect_again(cli, fake_abs, command):
    cli.keyring.write_text("legacy")
    cli.config.parent.mkdir(parents=True)
    cli.config.write_text(json.dumps({"baseUrl": fake_abs("key-123").url, "libraryId": "b1"}))
    assert cli(*command) == {"error": abs_backend.LOGIN_REJECTED_MESSAGE}


@pytest.mark.parametrize("call_backend", [
    lambda: abs_backend.start_playback("http://abs", "tok", "i1"),
    lambda: abs_backend.set_finished("http://abs", "tok", "i1", True),
    lambda: abs_backend.update_progress("http://abs", "tok", "i1", current_time=1, duration=2)])
def test_rejected_writes_say_to_connect_again(call_backend):
    err = HTTPError(url="http://abs", code=401, msg="Unauthorized", hdrs=None, fp=None)
    with patch("abs_backend.urlopen", side_effect=err):
        with pytest.raises(abs_backend.LoginRejectedError, match="Connect again"):
            call_backend()


# ---- Queued progress must never undo newer progress --------------------------
@pytest.fixture
def queue_path(tmp_path, monkeypatch):
    path = tmp_path / "pending.json"
    monkeypatch.setattr(abs_backend, "PENDING_PROGRESS_PATH", str(path))
    return path


@pytest.mark.parametrize("queued_at,last_update,sent", [
    (2000, 1000 * 1000, True),     # queued after the server's last update
    (1000, 2000 * 1000, False),    # listened elsewhere since
    (None, 1000 * 1000, False),    # queued by an older version: age unknown
    (None, None, True)])           # the server has no progress to lose
def test_flush_only_sends_progress_newer_than_the_servers(queue_path, queued_at, last_update, sent):
    entry = {"item_id": "i1", "current_time": 0, "duration": 100, "is_finished": False}
    if queued_at:
        entry["queued_at"] = queued_at
    queue_path.write_text(json.dumps([entry]))
    server = {"currentTime": 90, "lastUpdate": last_update} if last_update else None
    with patch("abs_backend.get_progress", return_value=server), \
         patch("abs_backend.update_progress") as update:
        assert abs_backend.flush_pending_progress("http://abs", "tok") == int(sent)
    assert update.called is sent
    assert json.loads(queue_path.read_text()) == []


def test_flush_keeps_the_queue_while_the_login_is_rejected(queue_path):
    abs_backend.queue_pending_progress("i1", 50, 100, False)
    with patch("abs_backend.get_progress", side_effect=abs_backend.LoginRejectedError("no")):
        assert abs_backend.flush_pending_progress("http://abs", "tok") == 0
    assert len(json.loads(queue_path.read_text())) == 1


def test_successful_sync_drops_the_older_queued_position(queue_path):
    abs_backend.queue_pending_progress("i1", 50, 100, False)
    abs_backend.queue_pending_progress("i2", 5, 100, False)
    with patch("abs_backend.update_progress"):
        abs_backend.sync_progress("http://abs", "tok", "i1", current_time=60, duration=100)
    assert [e["item_id"] for e in json.loads(queue_path.read_text())] == ["i2"]


def test_poll_reports_a_rejected_login(cli, fake_abs):
    cli.keyring.write_text("legacy")
    cli.config.parent.mkdir(parents=True)
    cli.config.write_text(json.dumps({"baseUrl": fake_abs("key-123").url, "libraryId": "",
                                      "podcastLibraryId": "p1"}))
    assert cli("poll") == {"error": abs_backend.LOGIN_REJECTED_MESSAGE}
