"""One web app hosting five independent MCP servers plus file, inquiry and legal routes.

  /<plugin-slug>/mcp                     streamable-HTTP MCP endpoint for that plugin
  /f/<token>/<filename>                  output file download (logged as file_downloaded)
  /inquire                               "need a custom version?" form (logged as inquiry_submitted)
  /privacy /terms /support               listing pages required by the plugin directory
  /.well-known/openai-apps-challenge     domain verification token (OPENAI_APPS_CHALLENGE)

Run:  uvicorn app:app --host 0.0.0.0 --port 8787     (from this folder)
"""
from __future__ import annotations

import contextlib
import html
import json
import os
import re
from datetime import datetime, timezone

from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from starlette.routing import Mount, Route

import common
from tools_calc import build_margin_server, build_timecard_server
from tools_docs import build_invoice_server, build_quote_server
from tools_pdf import build_pdf_server

SERVERS = {
    "invoice-generator": build_invoice_server(),
    "quote-estimate-builder": build_quote_server(),
    "time-card-calculator": build_timecard_server(),
    "margin-markup-calculator": build_margin_server(),
    "pdf-to-excel": build_pdf_server(),
}

_public_host = re.sub(r"^https?://", "", common.BASE_URL)
_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=[_public_host, "127.0.0.1:*", "localhost:*"],
    allowed_origins=["https://chatgpt.com", "https://chat.openai.com", common.BASE_URL],
)
_apps = {
    slug: srv.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True,
                                  transport_security=_security)
    for slug, srv in SERVERS.items()
}

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:16px/1.55 system-ui,sans-serif;max-width:640px;margin:40px auto;padding:0 16px;color:#1a2233}}
label{{display:block;margin:14px 0 4px;font-weight:600}}input,select,textarea{{width:100%;padding:9px;font:inherit;
border:1px solid #b9c0cc;border-radius:6px;box-sizing:border-box}}button{{margin-top:18px;padding:10px 18px;font:inherit;
font-weight:600;border:0;border-radius:6px;background:#1a2233;color:#fff;cursor:pointer}}small{{color:#5b6578}}</style>
</head><body>{body}</body></html>"""


def page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(PAGE.format(title=html.escape(title), body=body))


async def download(request: Request):
    token, filename = request.path_params["token"], request.path_params["filename"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,40}", token):
        return PlainTextResponse("Not found", status_code=404)
    folder = common.FILES_DIR / token
    meta_path = folder / "meta.json"
    if not meta_path.exists():
        return PlainTextResponse("This link has expired.", status_code=404)
    meta = json.loads(meta_path.read_text())
    if filename != meta["filename"]:
        return PlainTextResponse("Not found", status_code=404)
    if request.method == "GET":
        ua = request.headers.get("user-agent", "")
        is_bot = bool(re.search(r"bot|crawler|spider|preview|ChatGPT-User|OAI-SearchBot", ua, re.I))
        common.log_event(meta["plugin"], "file_downloaded", meta["run_id"], bot=is_bot)
    return FileResponse(folder / filename, filename=filename)


async def inquire(request: Request):
    plugin = request.query_params.get("p", "")
    run_id = request.query_params.get("r", "")
    if plugin not in SERVERS:
        plugin = ""
    if request.method == "GET":
        if plugin:
            common.log_event(plugin, "inquiry_viewed", run_id[:20])
        body = f"""<h1>Need this built for your business?</h1>
<p>{html.escape(common.BRAND)} builds custom versions of this tool: your branding, your numbering, your systems.
Tell us what you need and we'll reply by email.</p>
<form method="post"><input type="hidden" name="p" value="{html.escape(plugin)}">
<input type="hidden" name="r" value="{html.escape(run_id[:20])}">
<label>Name</label><input name="name" required maxlength="120">
<label>Work email</label><input name="email" type="email" required maxlength="200">
<label>Company</label><input name="company" maxlength="160">
<label>What do you need?</label><textarea name="need" rows="5" required maxlength="3000"></textarea>
<label>When do you need it?</label><select name="timeline" required><option value="">Choose…</option>
<option>This month</option><option>Within 3 months</option><option>Just exploring</option></select>
<button>Send</button><p><small>We use these details only to reply to you. See the <a href="/privacy">privacy policy</a>.</small></p>
</form>"""
        return page("Custom tool inquiry", body)
    form = await request.form()
    plugin = form.get("p", "") if form.get("p", "") in SERVERS else "unknown"
    email = str(form.get("email", "")).strip()[:200]
    need = str(form.get("need", "")).strip()[:3000]
    timeline = str(form.get("timeline", ""))[:40]
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not need:
        return page("Check the form", "<p>Please go back and add a valid email and a description.</p>")
    # Qualified = real contact + a concrete need + a timeline that is not "just exploring".
    qualified = len(need) >= 40 and timeline in ("This month", "Within 3 months")
    run_id = str(form.get("r", ""))[:20]
    common._ensure_dirs()
    with common.INQUIRIES_PATH.open("a") as fh:
        fh.write(json.dumps({
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "env": common.ENV, "plugin": plugin,
            "run_id": run_id, "name": str(form.get("name", ""))[:120], "email": email,
            "company": str(form.get("company", ""))[:160], "need": need, "timeline": timeline, "qualified": qualified,
        }) + "\n")
    common.log_event(plugin, "inquiry_submitted", run_id, qualified=qualified)
    return page("Thanks", "<h1>Thanks — we got it.</h1><p>We'll reply by email.</p>")


def _legal(name: str):
    async def handler(request: Request):
        path = os.path.join(os.path.dirname(__file__), "..", "legal", f"{name}.html")
        with open(path) as fh:
            return page(name.title(), fh.read().replace("{{BRAND}}", html.escape(common.BRAND)))
    return handler


async def challenge(request: Request):
    token = os.environ.get("OPENAI_APPS_CHALLENGE", "")
    return PlainTextResponse(token, status_code=200 if token else 404)


async def health(request: Request):
    return JSONResponse({"ok": True, "env": common.ENV, "plugins": list(SERVERS)})


@contextlib.asynccontextmanager
async def lifespan(app):
    common.purge_expired_files()
    async with contextlib.AsyncExitStack() as stack:
        for srv in SERVERS.values():
            await stack.enter_async_context(srv.session_manager.run())
        yield


app = Starlette(
    lifespan=lifespan,
    routes=[
        Route("/healthz", health),
        Route("/f/{token}/{filename}", download, methods=["GET", "HEAD"]),
        Route("/inquire", inquire, methods=["GET", "POST"]),
        Route("/privacy", _legal("privacy")),
        Route("/terms", _legal("terms")),
        Route("/support", _legal("support")),
        Route("/.well-known/openai-apps-challenge", challenge),
        *[Mount(f"/{slug}", app=a) for slug, a in _apps.items()],
    ],
)
