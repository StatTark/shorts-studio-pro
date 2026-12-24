"""Official TikTok API v2 client (Login Kit PKCE + Content Posting API Direct Post & Inbox)."""

from __future__ import annotations

import base64
import hashlib
import math
import secrets
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from .config import Settings
from .db import StudioDB

TIKTOK_AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_API_BASE = "https://open.tiktokapis.com/v2"
USER_INFO_FIELDS = "open_id,union_id,avatar_url,display_name,username,follower_count,likes_count,video_count"
VIDEO_LIST_FIELDS = "id,title,cover_image_url,share_url,create_time,duration,view_count,like_count"
MIN_CHUNK_BYTES = 5 * 1024 * 1024
MAX_CHUNK_BYTES = 64 * 1024 * 1024
DEFAULT_CHUNK_BYTES = 10 * 1024 * 1024


class TikTokApiError(RuntimeError):
    """Raised when TikTok API returns an error payload or non-2xx HTTP status."""


def generate_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def compute_chunk_plan(total_size: int) -> tuple[int, int]:
    """Return (chunk_size, total_chunk_count) complying with TikTok FILE_UPLOAD chunk rules."""
    if total_size <= 0:
        raise TikTokApiError("Video file is empty.")
    if total_size < MIN_CHUNK_BYTES:
        return total_size, 1
    if total_size <= MAX_CHUNK_BYTES:
        return total_size, 1
    chunk_size = DEFAULT_CHUNK_BYTES
    total_chunks = total_size // chunk_size
    if total_chunks < 1:
        return total_size, 1
    return chunk_size, total_chunks


class TikTokClient:
    def __init__(self, settings: Settings, db: StudioDB, http: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self.db = db
        self._http = http

    def build_authorize_url(self, user_id: str = "") -> tuple[str, str]:
        if not self.settings.tiktok_client_key:
            raise TikTokApiError("TIKTOK_CLIENT_KEY is not configured.")
        state = secrets.token_urlsafe(24)
        verifier, challenge = generate_pkce()
        self.db.save_oauth_state(state, verifier, user_id=user_id)
        params = {
            "client_key": self.settings.tiktok_client_key,
            "scope": self.settings.tiktok_scopes,
            "response_type": "code",
            "redirect_uri": self.settings.redirect_uri,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        return f"{TIKTOK_AUTH_URL}?{urlencode(params)}", state

    async def _client(self) -> tuple[httpx.AsyncClient, bool]:
        if self._http is not None:
            return self._http, False
        return httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=20.0)), True

    def _raise_if_tiktok_error(self, payload: dict[str, Any], context: str) -> None:
        err = payload.get("error")
        if isinstance(err, dict):
            code = str(err.get("code") or "ok")
            if code and code != "ok":
                msg = err.get("message") or code
                raise TikTokApiError(f"{context}: {code} — {msg}")
        elif isinstance(err, str) and err and err != "ok":
            desc = payload.get("error_description") or err
            raise TikTokApiError(f"{context}: {err} — {desc}")

    async def exchange_code(self, code: str, state: str) -> tuple[dict[str, Any], str]:
        popped = self.db.pop_oauth_state(state)
        if not popped:
            raise TikTokApiError("Invalid or expired OAuth state. Please try connecting again.")
        verifier, owner_user_id = popped
        client, owned = await self._client()
        try:
            resp = await client.post(
                f"{TIKTOK_API_BASE}/oauth/token/",
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={
                    "client_key": self.settings.tiktok_client_key,
                    "client_secret": self.settings.tiktok_client_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": self.settings.redirect_uri,
                    "code_verifier": verifier,
                },
            )
            payload = resp.json()
            if resp.status_code >= 400:
                self._raise_if_tiktok_error(payload, "OAuth token exchange failed")
                raise TikTokApiError(f"OAuth token exchange failed: HTTP {resp.status_code}")
            self._raise_if_tiktok_error(payload, "OAuth token exchange failed")
            now = int(time.time())
            access_token = payload["access_token"]
            refresh_token = payload["refresh_token"]
            open_id = payload["open_id"]
            expires_at = now + int(payload.get("expires_in", 86400))
            refresh_expires_at = now + int(payload.get("refresh_expires_in", 0))
            scope = payload.get("scope", "")

            profile = await self.fetch_user_info(access_token)
            if not owner_user_id:
                user = self.db.get_or_create_tiktok_user(
                    open_id,
                    profile.get("display_name") or "",
                    profile.get("username") or "",
                )
                owner_user_id = str(user["id"])
            record = {
                "open_id": open_id,
                "user_id": owner_user_id,
                "username": profile.get("username") or "",
                "display_name": profile.get("display_name") or profile.get("username") or open_id,
                "avatar_url": profile.get("avatar_url") or "",
                "follower_count": profile.get("follower_count") or 0,
                "likes_count": profile.get("likes_count") or 0,
                "video_count": profile.get("video_count") or 0,
                "access_token": access_token,
                "refresh_token": refresh_token,
                "token_scope": scope,
                "expires_at": expires_at,
                "refresh_expires_at": refresh_expires_at,
            }
            self.db.upsert_account(record)
            return record, owner_user_id
        finally:
            if owned:
                await client.aclose()

    async def refresh_account_token(self, open_id: str) -> dict[str, Any]:
        acc = self.db.get_account(open_id)
        if not acc:
            raise TikTokApiError(f"Unknown TikTok account: {open_id}")
        client, owned = await self._client()
        try:
            resp = await client.post(
                f"{TIKTOK_API_BASE}/oauth/token/",
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={
                    "client_key": self.settings.tiktok_client_key,
                    "client_secret": self.settings.tiktok_client_secret,
                    "grant_type": "refresh_token",
                    "refresh_token": acc["refresh_token"],
                },
            )
            payload = resp.json()
            if resp.status_code >= 400:
                self._raise_if_tiktok_error(payload, "Token refresh failed")
                raise TikTokApiError(f"Token refresh failed: HTTP {resp.status_code}")
            self._raise_if_tiktok_error(payload, "Token refresh failed")
            now = int(time.time())
            acc["access_token"] = payload["access_token"]
            acc["refresh_token"] = payload.get("refresh_token") or acc["refresh_token"]
            acc["expires_at"] = now + int(payload.get("expires_in", 86400))
            if payload.get("refresh_expires_in"):
                acc["refresh_expires_at"] = now + int(payload["refresh_expires_in"])
            if payload.get("scope"):
                acc["token_scope"] = payload["scope"]
            try:
                profile = await self.fetch_user_info(acc["access_token"])
                for key in ("username", "display_name", "avatar_url", "follower_count", "likes_count", "video_count"):
                    if profile.get(key) is not None:
                        acc[key] = profile[key]
            except TikTokApiError:
                pass
            self.db.upsert_account(acc)
            return acc
        finally:
            if owned:
                await client.aclose()

    async def get_valid_access_token(self, open_id: str) -> str:
        acc = self.db.get_account(open_id)
        if not acc:
            raise TikTokApiError(f"Connected TikTok account not found: {open_id}")
        if int(acc["expires_at"]) <= int(time.time()) + 300:
            acc = await self.refresh_account_token(open_id)
        return str(acc["access_token"])

    async def fetch_user_info(self, access_token: str) -> dict[str, Any]:
        client, owned = await self._client()
        try:
            resp = await client.get(
                f"{TIKTOK_API_BASE}/user/info/",
                params={"fields": USER_INFO_FIELDS},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            payload = resp.json()
            if resp.status_code >= 400:
                self._raise_if_tiktok_error(payload, "Fetch user info failed")
                raise TikTokApiError(f"Fetch user info failed: HTTP {resp.status_code}")
            self._raise_if_tiktok_error(payload, "Fetch user info failed")
            return dict((payload.get("data") or {}).get("user") or {})
        finally:
            if owned:
                await client.aclose()

    async def fetch_video_list(self, open_id: str, max_count: int = 8) -> list[dict[str, Any]]:
        token = await self.get_valid_access_token(open_id)
        client, owned = await self._client()
        try:
            resp = await client.post(
                f"{TIKTOK_API_BASE}/video/list/",
                params={"fields": VIDEO_LIST_FIELDS},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json={"max_count": max_count},
            )
            payload = resp.json()
            if resp.status_code >= 400:
                self._raise_if_tiktok_error(payload, "Fetch video list failed")
                raise TikTokApiError(f"Fetch video list failed: HTTP {resp.status_code}")
            self._raise_if_tiktok_error(payload, "Fetch video list failed")
            return list((payload.get("data") or {}).get("videos") or [])
        finally:
            if owned:
                await client.aclose()

    async def query_creator_info(self, open_id: str) -> dict[str, Any]:
        token = await self.get_valid_access_token(open_id)
        client, owned = await self._client()
        try:
            resp = await client.post(
                f"{TIKTOK_API_BASE}/post/publish/creator_info/query/",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=UTF-8",
                },
            )
            payload = resp.json()
            if resp.status_code >= 400:
                self._raise_if_tiktok_error(payload, "Creator info query failed")
                raise TikTokApiError(f"Creator info query failed: HTTP {resp.status_code}")
            self._raise_if_tiktok_error(payload, "Creator info query failed")
            return dict(payload.get("data") or {})
        finally:
            if owned:
                await client.aclose()

    async def publish_video_file(
        self,
        *,
        open_id: str,
        video_path: Path,
        title: str,
        privacy_level: str,
        allow_comment: bool,
        allow_duet: bool,
        allow_stitch: bool,
        brand_content_toggle: bool,
        brand_organic_toggle: bool,
        mode: str = "direct",
    ) -> dict[str, Any]:
        if not video_path.is_file():
            raise TikTokApiError(f"Video file not found: {video_path}")
        if brand_content_toggle and privacy_level == "SELF_ONLY":
            raise TikTokApiError("Branded content visibility cannot be set to private (SELF_ONLY).")

        total_size = video_path.stat().st_size
        chunk_size, total_chunks = compute_chunk_plan(total_size)
        token = await self.get_valid_access_token(open_id)

        endpoint = (
            f"{TIKTOK_API_BASE}/post/publish/inbox/video/init/"
            if mode == "inbox"
            else f"{TIKTOK_API_BASE}/post/publish/video/init/"
        )

        body: dict[str, Any] = {
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": total_size,
                "chunk_size": chunk_size,
                "total_chunk_count": total_chunks,
            }
        }
        if mode != "inbox":
            body["post_info"] = {
                "title": title[:2200],
                "privacy_level": privacy_level,
                "disable_comment": not allow_comment,
                "disable_duet": not allow_duet,
                "disable_stitch": not allow_stitch,
                "brand_content_toggle": bool(brand_content_toggle),
                "brand_organic_toggle": bool(brand_organic_toggle),
            }

        client, owned = await self._client()
        try:
            init_resp = await client.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=UTF-8",
                },
                json=body,
            )
            init_payload = init_resp.json()
            if init_resp.status_code >= 400:
                self._raise_if_tiktok_error(init_payload, "TikTok video publish init failed")
                raise TikTokApiError(f"TikTok video publish init failed: HTTP {init_resp.status_code}")
            self._raise_if_tiktok_error(init_payload, "TikTok video publish init failed")

            data = init_payload.get("data") or {}
            publish_id = str(data.get("publish_id") or "")
            upload_url = str(data.get("upload_url") or "")
            if not publish_id or not upload_url:
                raise TikTokApiError("TikTok init response missing publish_id or upload_url.")

            with video_path.open("rb") as fh:
                for idx in range(total_chunks):
                    start = idx * chunk_size
                    is_last = idx == total_chunks - 1
                    length = (total_size - start) if is_last else chunk_size
                    chunk = fh.read(length)
                    end = start + len(chunk) - 1
                    put_resp = await client.put(
                        upload_url,
                        headers={
                            "Content-Type": "video/mp4",
                            "Content-Length": str(len(chunk)),
                            "Content-Range": f"bytes {start}-{end}/{total_size}",
                        },
                        content=chunk,
                    )
                    if put_resp.status_code not in (200, 201, 206):
                        raise TikTokApiError(
                            f"Video chunk {idx + 1}/{total_chunks} upload failed: HTTP {put_resp.status_code}"
                        )

            return {"publish_id": publish_id, "mode": mode}
        finally:
            if owned:
                await client.aclose()

    async def fetch_publish_status(self, open_id: str, publish_id: str) -> dict[str, Any]:
        token = await self.get_valid_access_token(open_id)
        client, owned = await self._client()
        try:
            resp = await client.post(
                f"{TIKTOK_API_BASE}/post/publish/status/fetch/",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=UTF-8",
                },
                json={"publish_id": publish_id},
            )
            payload = resp.json()
            if resp.status_code >= 400:
                self._raise_if_tiktok_error(payload, "Fetch publish status failed")
                raise TikTokApiError(f"Fetch publish status failed: HTTP {resp.status_code}")
            self._raise_if_tiktok_error(payload, "Fetch publish status failed")
            return dict(payload.get("data") or {})
        finally:
            if owned:
                await client.aclose()
