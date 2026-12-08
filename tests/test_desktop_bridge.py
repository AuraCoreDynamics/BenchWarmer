"""Tests for BenchWarmer non-TCP pywebview desktop bridge and launcher."""

from __future__ import annotations

import sys
import types
from unittest import mock

from benchwarmer.api import BenchWarmer
from benchwarmer.web.desktop import (
    PyWebViewApi,
    _render_inlined_desktop_html,
    launch_desktop,
)
from benchwarmer.web.server import dispatch_api_request


def test_dispatch_api_request_and_pywebview_api() -> None:
    bw = BenchWarmer()
    try:
        status, meta = dispatch_api_request(bw, "GET", "/api/metadata")
        assert status == 200
        assert isinstance(meta, dict)

        api = PyWebViewApi(bw)
        res = api.request("GET", "/api/models?query=llama")
        assert res["status"] == 200
        assert isinstance(res["data"], list)

        bad_status, _ = dispatch_api_request(bw, "GET", "/api/nonexistent")
        assert bad_status == 404
    finally:
        bw.close()


def test_render_inlined_desktop_html_contains_shim_and_assets() -> None:
    html = _render_inlined_desktop_html()
    assert "window.pywebview" in html
    assert "<style>" in html
    assert "/static/styles.css" not in html
    assert "/static/app.js" not in html


def test_launch_desktop_uses_pywebview_without_tcp() -> None:
    created = {}
    started = {}

    def _fake_create_window(title, **kwargs):
        created["title"] = title
        created.update(kwargs)
        return mock.MagicMock()

    def _fake_start(icon=None):
        started["icon"] = icon

    fake_webview = types.SimpleNamespace(
        create_window=_fake_create_window,
        start=_fake_start,
    )
    with mock.patch.dict(sys.modules, {"webview": fake_webview}):
        rc = launch_desktop(fallback_to_web=False)
    assert rc == 0
    assert "BenchWarmer" in created["title"]
    assert isinstance(created["js_api"], PyWebViewApi)
    assert "html" in created and "window.pywebview" in created["html"]

