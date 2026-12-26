"""Non-TCP Desktop Window launcher for BenchWarmer using pywebview."""

from __future__ import annotations

import inspect
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from benchwarmer.api import BenchWarmer
from benchwarmer.web.server import (
    DEFAULT_LOOPBACK,
    STATIC_DIR,
    dispatch_api_request,
    run_web_server,
)

_LOG = logging.getLogger("benchwarmer.desktop")

_FETCH_SHIM_SCRIPT = """<script>
(function () {
  var origFetch = window.fetch ? window.fetch.bind(window) : null;
  function waitForBridge() {
    if (window.pywebview && window.pywebview.api && window.pywebview.api.request) {
      return Promise.resolve(window.pywebview.api);
    }
    return new Promise(function (resolve) {
      window.addEventListener("pywebviewready", function () {
        resolve(window.pywebview.api);
      }, { once: true });
    });
  }
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || "";
    if (url.indexOf("/api/") === 0 || url.indexOf("api/") === 0) {
      var normPath = url.indexOf("/") === 0 ? url : "/" + url;
      var method = ((init && init.method) || "GET").toUpperCase();
      var body = null;
      if (init && typeof init.body === "string" && init.body.length > 0) {
        try { body = JSON.parse(init.body); } catch (e) { body = null; }
      } else if (init && init.body && typeof init.body === "object") {
        body = init.body;
      }
      return waitForBridge().then(function (api) {
        return api.request(method, normPath, body);
      }).then(function (res) {
        var status = Number(res && res.status || 200);
        var data = res ? res.data : null;
        return {
          ok: status >= 200 && status < 300,
          status: status,
          statusText: status < 300 ? "OK" : "Error",
          json: function () { return Promise.resolve(data); },
          text: function () { return Promise.resolve(JSON.stringify(data)); }
        };
      });
    }
    if (origFetch) return origFetch(input, init);
    return Promise.reject(new Error("Unsupported fetch URL in desktop mode: " + url));
  };
})();
</script>"""


class PyWebViewApi:
    """In-process JavaScript bridge exposed to pywebview (`window.pywebview.api`)."""

    def __init__(self, bw: BenchWarmer) -> None:
        self.bw = bw

    def request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        status, data = dispatch_api_request(self.bw, method, path, body=body)
        return {"status": status, "data": data}


def _render_inlined_desktop_html(static_dir: Path = STATIC_DIR) -> str:
    index_html = (static_dir / "index.html").read_text(encoding="utf-8")
    styles_css = (static_dir / "styles.css").read_text(encoding="utf-8")
    app_js = (static_dir / "app.js").read_text(encoding="utf-8").replace("</script>", "<\\/script>")

    html = index_html.replace(
        '<link rel="stylesheet" href="/static/styles.css">',
        f"<style>\n{styles_css}\n</style>",
    )
    html = html.replace(
        '<script src="/static/app.js"></script>',
        f"{_FETCH_SHIM_SCRIPT}\n<script>\n{app_js}\n</script>",
    )
    return html


def _set_windows_app_user_model_id() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "AuraCoreDynamics.BenchWarmer"
        )
    except Exception:
        pass


def launch_desktop(
    *,
    db_path: Optional[str] = None,
    host: str = DEFAULT_LOOPBACK,
    port: int = 8765,
    open_browser: bool = True,
    fallback_to_web: bool = True,
) -> int:
    """Launch BenchWarmer in a native non-TCP pywebview window, falling back to HTTP server on error."""
    _set_windows_app_user_model_id()
    bw = BenchWarmer(db_path=db_path)
    try:
        import webview

        html = _render_inlined_desktop_html(STATIC_DIR)
        api = PyWebViewApi(bw)
        webview.create_window(
            "BenchWarmer - Offline LLM Benchmark Oracle",
            html=html,
            js_api=api,
            width=1280,
            height=840,
            min_size=(900, 620),
        )
        start_kwargs: Dict[str, Any] = {}
        try:
            if "icon" in inspect.signature(webview.start).parameters:
                ico = STATIC_DIR / "benchwarmer.ico"
                if ico.is_file():
                    start_kwargs["icon"] = str(ico)
        except Exception:
            pass
        webview.start(**start_kwargs)
        return 0
    except Exception as exc:
        if not fallback_to_web:
            _LOG.error("pywebview desktop launch failed: %s", exc)
            return 1
        _LOG.warning("pywebview unavailable (%s); falling back to loopback web server.", exc)
        bw.close()
        run_web_server(host=host, port=port, open_browser=open_browser, db_path=db_path)
        return 0
    finally:
        try:
            bw.close()
        except Exception:
            pass

