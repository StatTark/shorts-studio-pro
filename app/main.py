"""FastAPI application for Shorts Studio Pro (public multi-user TikTok creator SaaS)."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse

from .config import Settings, load_settings
from .db import StudioDB, verify_password
from .scheduler import execute_publish_job, scheduler_loop
from .templates import (
    render_landing,
    render_login,
    render_privacy,
    render_register,
    render_studio,
    render_terms,
)
from .tiktok import TikTokApiError, TikTokClient

SESSION_COOKIE = "ssp_session"


def _sign_session(secret: str, user_id: str, issued_at: int) -> str:
    payload = f"u:{user_id}:{issued_at}"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}:{sig}"


def _verify_session(secret: str, token: str | None) -> str | None:
    if not token:
        return None
    parts = token.split(":")
    if len(parts) != 4 or parts[0] != "u":
        return None
    user_id = parts[1]
    try:
        issued = int(parts[2])
    except ValueError:
        return None
    if int(time.time()) - issued > 30 * 86400:
        return None
    expected = _sign_session(secret, user_id, issued)
    return user_id if hmac.compare_digest(expected, token) else None


def _is_https_request(request: Request) -> bool:
    return (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
    )


def _set_session_cookie(resp: RedirectResponse, secret: str, user_id: str, request: Request) -> None:
    resp.set_cookie(
        SESSION_COOKIE,
        _sign_session(secret, user_id, int(time.time())),
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        max_age=30 * 86400,
    )


def _parse_iso_to_epoch(iso_str: str | None) -> int | None:
    if not iso_str or not iso_str.strip():
        return None
    raw = iso_str.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _safe_account_view(acc: dict[str, Any]) -> dict[str, Any]:
    return {
        "open_id": acc["open_id"],
        "user_id": acc.get("user_id") or "",
        "username": acc.get("username") or "",
        "display_name": acc.get("display_name") or "",
        "avatar_url": acc.get("avatar_url") or "",
        "follower_count": int(acc.get("follower_count") or 0),
        "likes_count": int(acc.get("likes_count") or 0),
        "video_count": int(acc.get("video_count") or 0),
        "token_scope": acc.get("token_scope") or "",
        "expires_at": int(acc.get("expires_at") or 0),
        "updated_at": int(acc.get("updated_at") or 0),
    }


def create_app(
    settings: Settings | None = None,
    *,
    tiktok_client: TikTokClient | None = None,
    enable_scheduler: bool = True,
) -> FastAPI:
    cfg = settings or load_settings()
    db = StudioDB(cfg.db_path)
    tiktok = tiktok_client or TikTokClient(cfg, db)
    stop_event = asyncio.Event()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        task = None
        if enable_scheduler:
            task = asyncio.create_task(scheduler_loop(cfg, db, tiktok, stop_event))
        try:
            yield
        finally:
            stop_event.set()
            if task is not None:
                try:
                    await asyncio.wait_for(task, timeout=5)
                except Exception:
                    task.cancel()

    app = FastAPI(title=cfg.app_name, lifespan=lifespan)
    app.state.settings = cfg
    app.state.db = db
    app.state.tiktok = tiktok

    def current_user(request: Request) -> dict[str, Any] | None:
        uid = _verify_session(cfg.session_secret, request.cookies.get(SESSION_COOKIE))
        if not uid:
            return None
        return db.get_user_by_id(uid)

    def require_user(request: Request) -> dict[str, Any]:
        user = current_user(request)
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required")
        return user

    def require_api_key(authorization: str | None = Header(default=None)) -> None:
        if not cfg.api_key:
            raise HTTPException(status_code=503, detail="STUDIO_API_KEY is not configured")
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing Bearer API key")
        token = authorization[7:].strip()
        if not hmac.compare_digest(token, cfg.api_key):
            raise HTTPException(status_code=403, detail="Invalid API key")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "ok": True,
            "app": cfg.app_name,
            "base_url": cfg.base_url,
            "accounts_connected": len(db.list_accounts()),
        }

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        return HTMLResponse(render_landing(cfg.app_name, current_user(request)))

    @app.get("/terms", response_class=HTMLResponse)
    async def terms() -> HTMLResponse:
        return HTMLResponse(render_terms(cfg.app_name, cfg.base_url))

    @app.get("/privacy", response_class=HTMLResponse)
    async def privacy() -> HTMLResponse:
        return HTMLResponse(render_privacy(cfg.app_name, cfg.base_url))

    @app.get("/register", response_class=HTMLResponse)
    async def register_page(request: Request, plan: str = Query(default="free")) -> Any:
        if current_user(request):
            return RedirectResponse("/studio", status_code=302)
        safe_plan = plan if plan in ("free", "pro", "agency") else "free"
        return HTMLResponse(render_register(cfg.app_name, plan=safe_plan))

    @app.post("/register")
    async def register_submit(
        request: Request,
        name: str = Form(...),
        email: str = Form(...),
        password: str = Form(...),
        plan: str = Form(default="free"),
    ) -> Any:
        clean_email = email.strip().lower()
        clean_name = name.strip()
        if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
            return HTMLResponse(
                render_register(cfg.app_name, "Please enter a valid email address.", plan=plan),
                status_code=400,
            )
        if len(password) < 8:
            return HTMLResponse(
                render_register(cfg.app_name, "Password must be at least 8 characters long.", plan=plan),
                status_code=400,
            )
        try:
            user = db.create_user(
                email=clean_email,
                name=clean_name,
                password=password,
                plan=plan if plan in ("free", "pro", "agency") else "free",
            )
        except sqlite3.IntegrityError:
            return HTMLResponse(
                render_register(cfg.app_name, "An account with this email already exists. Please sign in.", plan=plan),
                status_code=409,
            )
        resp = RedirectResponse("/studio?ok=Welcome+to+Shorts+Studio+Pro!+Connect+your+first+TikTok+channel.", status_code=302)
        _set_session_cookie(resp, cfg.session_secret, str(user["id"]), request)
        return resp

    @app.get("/login", response_class=HTMLResponse)
    async def login_page(request: Request) -> Any:
        if current_user(request):
            return RedirectResponse("/studio", status_code=302)
        return HTMLResponse(render_login(cfg.app_name))

    @app.post("/login")
    async def login_submit(
        request: Request,
        email: str = Form(...),
        password: str = Form(...),
    ) -> Any:
        user = db.get_user_by_email(email)
        if not user or not verify_password(password, str(user["password_hash"])):
            return HTMLResponse(
                render_login(cfg.app_name, "Invalid email address or password."),
                status_code=401,
            )
        resp = RedirectResponse("/studio", status_code=302)
        _set_session_cookie(resp, cfg.session_secret, str(user["id"]), request)
        return resp

    @app.post("/logout")
    async def logout() -> RedirectResponse:
        resp = RedirectResponse("/", status_code=302)
        resp.delete_cookie(SESSION_COOKIE)
        return resp

    @app.get("/studio", response_class=HTMLResponse)
    async def studio_page(
        request: Request,
        account: str = Query(default=""),
        ok: str = Query(default=""),
        err: str = Query(default=""),
    ) -> Any:
        user = current_user(request)
        if not user:
            return RedirectResponse("/login", status_code=302)
        uid = str(user["id"])
        accounts = db.list_accounts(user_id=uid)
        selected = account if any(a["open_id"] == account for a in accounts) else (accounts[0]["open_id"] if accounts else "")
        jobs = db.list_jobs(limit=30, user_id=uid)
        return HTMLResponse(
            render_studio(cfg.app_name, user, accounts, jobs, selected, flash_ok=ok, flash_err=err)
        )

    @app.get("/auth/tiktok/login")
    async def tiktok_oauth_start(request: Request) -> RedirectResponse:
        user = current_user(request)
        uid = str(user["id"]) if user else ""
        try:
            url, _ = tiktok.build_authorize_url(user_id=uid)
        except TikTokApiError as exc:
            dest = "/studio" if user else "/login"
            return RedirectResponse(f"{dest}?err={quote(str(exc))}", status_code=302)
        return RedirectResponse(url, status_code=302)

    @app.get("/auth/tiktok/callback")
    async def tiktok_oauth_callback(
        request: Request,
        code: str = Query(default=""),
        state: str = Query(default=""),
        error: str = Query(default=""),
        error_description: str = Query(default=""),
    ) -> RedirectResponse:
        if error:
            msg = error_description or error
            return RedirectResponse(f"/studio?err={quote(f'TikTok authorization failed: {msg}')}", status_code=302)
        if not code or not state:
            return RedirectResponse(f"/studio?err={quote('Missing OAuth code or state.')}", status_code=302)
        try:
            acc, owner_uid = await tiktok.exchange_code(code, state)
        except TikTokApiError as exc:
            return RedirectResponse(f"/studio?err={quote(str(exc))}", status_code=302)
        uname = acc.get("username") or acc.get("display_name") or acc["open_id"]
        resp = RedirectResponse(
            f"/studio?account={quote(acc['open_id'])}&ok={quote(f'Connected TikTok channel: {uname}')}",
            status_code=302,
        )
        if not current_user(request):
            _set_session_cookie(resp, cfg.session_secret, owner_uid, request)
        return resp

    @app.post("/studio/accounts/{open_id}/refresh")
    async def studio_refresh_account(open_id: str, request: Request) -> RedirectResponse:
        user = current_user(request)
        if not user:
            return RedirectResponse("/login", status_code=302)
        if not db.get_account(open_id, user_id=str(user["id"])):
            return RedirectResponse("/studio?err=Channel+not+found", status_code=302)
        try:
            await tiktok.refresh_account_token(open_id)
            return RedirectResponse(
                f"/studio?account={quote(open_id)}&ok={quote('Account token and profile refreshed.')}",
                status_code=302,
            )
        except TikTokApiError as exc:
            return RedirectResponse(f"/studio?account={quote(open_id)}&err={quote(str(exc))}", status_code=302)

    @app.post("/studio/accounts/{open_id}/disconnect")
    async def studio_disconnect_account(open_id: str, request: Request) -> RedirectResponse:
        user = current_user(request)
        if not user:
            return RedirectResponse("/login", status_code=302)
        db.delete_account(open_id, user_id=str(user["id"]))
        return RedirectResponse(f"/studio?ok={quote('TikTok channel disconnected.')}", status_code=302)

    @app.post("/studio/jobs/{job_id}/delete")
    async def studio_delete_job(job_id: str, request: Request) -> RedirectResponse:
        user = current_user(request)
        if not user:
            return RedirectResponse("/login", status_code=302)
        job = db.get_job(job_id, user_id=str(user["id"]))
        if job and job.get("video_path"):
            try:
                Path(job["video_path"]).unlink(missing_ok=True)
            except OSError:
                pass
        db.delete_job(job_id, user_id=str(user["id"]))
        return RedirectResponse("/studio", status_code=302)

    @app.get("/studio/accounts/{open_id}/creator-info")
    async def studio_creator_info(open_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
        if not db.get_account(open_id, user_id=str(user["id"])):
            raise HTTPException(status_code=404, detail="Connected TikTok channel not found")
        try:
            return await tiktok.query_creator_info(open_id)
        except TikTokApiError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @app.get("/studio/accounts/{open_id}/videos")
    async def studio_recent_videos(open_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
        if not db.get_account(open_id, user_id=str(user["id"])):
            raise HTTPException(status_code=404, detail="Connected TikTok channel not found")
        try:
            videos = await tiktok.fetch_video_list(open_id)
            return {"videos": videos}
        except TikTokApiError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    async def _handle_publish_submission(
        *,
        user_id: str | None,
        open_id: str,
        video: UploadFile,
        title: str,
        privacy_level: str,
        mode: str,
        allow_comment: bool,
        allow_duet: bool,
        allow_stitch: bool,
        brand_content_toggle: bool,
        brand_organic_toggle: bool,
        publish_at: str | None,
    ) -> dict[str, Any]:
        acc = db.get_account(open_id, user_id=user_id)
        if not acc:
            raise HTTPException(status_code=404, detail=f"Connected TikTok account not found: {open_id}")
        if mode not in ("direct", "inbox"):
            raise HTTPException(status_code=400, detail="mode must be 'direct' or 'inbox'")
        if mode == "direct" and not privacy_level:
            raise HTTPException(status_code=400, detail="privacy_level is required for direct post")
        if brand_content_toggle and privacy_level == "SELF_ONLY":
            raise HTTPException(status_code=400, detail="Branded content cannot use SELF_ONLY privacy")

        try:
            publish_epoch = _parse_iso_to_epoch(publish_at)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid publish_at timestamp: {exc}")

        job_id = f"job_{secrets.token_hex(8)}"
        ext = Path(video.filename or "video.mp4").suffix or ".mp4"
        dest = cfg.uploads_dir / f"{job_id}{ext}"
        total = 0
        with dest.open("wb") as out:
            while True:
                chunk = await video.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                total += len(chunk)
        if total <= 0:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Uploaded video file is empty")

        is_future = publish_epoch is not None and publish_epoch > int(time.time()) + 15
        job_record = {
            "id": job_id,
            "user_id": str(acc.get("user_id") or user_id or ""),
            "open_id": open_id,
            "mode": mode,
            "title": title.strip()[:2200],
            "privacy_level": privacy_level or "SELF_ONLY",
            "allow_comment": allow_comment,
            "allow_duet": allow_duet,
            "allow_stitch": allow_stitch,
            "brand_content_toggle": brand_content_toggle,
            "brand_organic_toggle": brand_organic_toggle,
            "video_path": str(dest),
            "video_size": total,
            "publish_at": publish_epoch,
            "status": "scheduled" if is_future else "queued",
        }
        db.create_job(job_record)

        if is_future:
            return db.get_job(job_id) or job_record

        try:
            return await execute_publish_job(db, tiktok, job_id)
        except TikTokApiError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @app.post("/studio/publish")
    async def studio_publish(
        user: dict[str, Any] = Depends(require_user),
        open_id: str = Form(...),
        video: UploadFile = File(...),
        title: str = Form(...),
        privacy_level: str = Form(default=""),
        mode: str = Form(default="direct"),
        allow_comment: bool = Form(default=False),
        allow_duet: bool = Form(default=False),
        allow_stitch: bool = Form(default=False),
        brand_content_toggle: bool = Form(default=False),
        brand_organic_toggle: bool = Form(default=False),
        publish_at: str | None = Form(default=None),
    ) -> dict[str, Any]:
        return await _handle_publish_submission(
            user_id=str(user["id"]),
            open_id=open_id,
            video=video,
            title=title,
            privacy_level=privacy_level,
            mode=mode,
            allow_comment=allow_comment,
            allow_duet=allow_duet,
            allow_stitch=allow_stitch,
            brand_content_toggle=brand_content_toggle,
            brand_organic_toggle=brand_organic_toggle,
            publish_at=publish_at,
        )

    @app.get("/studio/jobs/{job_id}/status")
    async def studio_job_status(job_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
        job = db.get_job(job_id, user_id=str(user["id"]))
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        tt_data = None
        if job.get("tiktok_publish_id"):
            try:
                tt_data = await tiktok.fetch_publish_status(job["open_id"], job["tiktok_publish_id"])
                tt_status = str(tt_data.get("status") or "")
                if tt_status:
                    new_state = "published" if tt_status == "PUBLISH_COMPLETE" else ("failed" if tt_status == "FAILED" else job["status"])
                    db.update_job(job_id, status=new_state, tiktok_status=tt_status, error=str(tt_data.get("fail_reason") or ""))
                    job = db.get_job(job_id) or job
            except TikTokApiError as exc:
                tt_data = {"error": str(exc)}
        return {"job": job, "tiktok": tt_data}

    # --- Headless CLI API (/api/v1/*) for shorts-studio distribute.py ---

    @app.get("/api/v1/accounts")
    async def api_list_accounts(_key: None = Depends(require_api_key)) -> dict[str, Any]:
        return {"accounts": [_safe_account_view(a) for a in db.list_accounts()]}

    @app.get("/api/v1/accounts/{open_id}/creator-info")
    async def api_creator_info(open_id: str, _key: None = Depends(require_api_key)) -> dict[str, Any]:
        try:
            return await tiktok.query_creator_info(open_id)
        except TikTokApiError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    @app.post("/api/v1/publish")
    async def api_publish(
        _key: None = Depends(require_api_key),
        open_id: str = Form(...),
        video: UploadFile = File(...),
        title: str = Form(...),
        privacy_level: str = Form(default="SELF_ONLY"),
        mode: str = Form(default="direct"),
        allow_comment: bool = Form(default=True),
        allow_duet: bool = Form(default=True),
        allow_stitch: bool = Form(default=True),
        brand_content_toggle: bool = Form(default=False),
        brand_organic_toggle: bool = Form(default=False),
        publish_at: str | None = Form(default=None),
    ) -> dict[str, Any]:
        return await _handle_publish_submission(
            user_id=None,
            open_id=open_id,
            video=video,
            title=title,
            privacy_level=privacy_level,
            mode=mode,
            allow_comment=allow_comment,
            allow_duet=allow_duet,
            allow_stitch=allow_stitch,
            brand_content_toggle=brand_content_toggle,
            brand_organic_toggle=brand_organic_toggle,
            publish_at=publish_at,
        )

    @app.get("/api/v1/jobs")
    async def api_list_jobs(_key: None = Depends(require_api_key), limit: int = 50) -> dict[str, Any]:
        return {"jobs": db.list_jobs(limit=min(limit, 200))}

    @app.delete("/api/v1/jobs/{job_id}")
    async def api_delete_job(job_id: str, _key: None = Depends(require_api_key)) -> dict[str, Any]:
        job = db.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        vp = job.get("video_path")
        if vp:
            try:
                Path(vp).unlink(missing_ok=True)
            except OSError:
                pass
        db.delete_job(job_id)
        return {"deleted": True, "id": job_id}

    @app.get("/api/v1/jobs/{job_id}/status")
    async def api_job_status(job_id: str, _key: None = Depends(require_api_key)) -> dict[str, Any]:
        job = db.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        tt_data = None
        if job.get("tiktok_publish_id"):
            try:
                tt_data = await tiktok.fetch_publish_status(job["open_id"], job["tiktok_publish_id"])
                tt_status = str(tt_data.get("status") or "")
                if tt_status:
                    new_state = "published" if tt_status == "PUBLISH_COMPLETE" else ("failed" if tt_status == "FAILED" else job["status"])
                    db.update_job(job_id, status=new_state, tiktok_status=tt_status, error=str(tt_data.get("fail_reason") or ""))
                    job = db.get_job(job_id) or job
            except TikTokApiError as exc:
                tt_data = {"error": str(exc)}
        return {"job": job, "tiktok": tt_data}

    # --- TikTok URL Property Verification file (e.g. /tiktokXXXX.txt) ---

    @app.get("/{verify_file}")
    async def tiktok_domain_verify(verify_file: str) -> PlainTextResponse:
        if cfg.verify_filename and verify_file == cfg.verify_filename and cfg.verify_content:
            return PlainTextResponse(cfg.verify_content)
        raise HTTPException(status_code=404, detail="Not Found")

    return app


app = create_app()
