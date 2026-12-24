"""HTML/CSS/JS views for Shorts Studio Pro (public multi-user SaaS, TikTok UX-compliant)."""

from __future__ import annotations

import html
import json
from typing import Any

LOGO_SVG = """<svg width="28" height="28" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<rect width="32" height="32" rx="8" fill="#111827"/>
<rect x="1" y="1" width="30" height="30" rx="7" stroke="#22D3EE" stroke-opacity="0.45" stroke-width="1.5"/>
<path d="M12 9.5L23 16L12 22.5V9.5Z" fill="#22D3EE"/>
<circle cx="9" cy="22.5" r="2.2" fill="#F97316"/>
</svg>"""

BASE_CSS = """
:root {
  --bg: #0b0f17;
  --surface: #121826;
  --surface-2: #192235;
  --border: #263248;
  --text: #f3f6fb;
  --muted: #93a4be;
  --accent: #22d3ee;
  --accent-2: #f97316;
  --ok: #34d399;
  --warn: #fbbf24;
  --err: #f87171;
  --radius: 12px;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 24px;
  border-bottom: 1px solid var(--border);
  background: rgba(11, 15, 23, 0.94);
  position: sticky;
  top: 0;
  z-index: 20;
}
.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-weight: 700;
  font-size: 16px;
  color: var(--text);
  letter-spacing: -0.01em;
}
.brand:hover { text-decoration: none; }
.nav-links { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 9px 16px;
  border-radius: 9px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--text);
  font-weight: 600;
  font-size: 14px;
  cursor: pointer;
}
.btn:hover:not(:disabled) { border-color: var(--accent); text-decoration: none; }
.btn:disabled { opacity: 0.45; cursor: not-allowed; }
.btn-primary {
  background: var(--accent);
  color: #07121b;
  border-color: var(--accent);
}
.btn-primary:hover:not(:disabled) { filter: brightness(1.06); }
.btn-tiktok {
  background: #111827;
  color: #ffffff;
  border-color: rgba(34,211,238,0.5);
}
.btn-danger { border-color: rgba(248,113,113,0.45); color: var(--err); }
.btn-sm { padding: 5px 10px; font-size: 12px; }
.container { max-width: 1180px; margin: 0 auto; padding: 28px 20px 64px; }
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px;
}
.muted { color: var(--muted); font-size: 13px; }
.badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  border: 1px solid var(--border);
  background: var(--surface-2);
}
.badge-ok { color: var(--ok); border-color: rgba(52,211,153,0.35); }
.badge-warn { color: var(--warn); border-color: rgba(251,191,36,0.35); }
.badge-err { color: var(--err); border-color: rgba(248,113,113,0.35); }
.alert {
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  font-size: 13px;
  margin-bottom: 16px;
}
.alert-ok { border-color: rgba(52,211,153,0.45); color: var(--ok); }
.alert-err { border-color: rgba(248,113,113,0.45); color: var(--err); }
.alert-warn { border-color: rgba(251,191,36,0.45); color: var(--warn); }
label.field-label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 6px;
  color: var(--text);
}
input[type="text"], input[type="email"], input[type="password"], input[type="datetime-local"], input[type="file"], select, textarea {
  width: 100%;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: #0d1320;
  color: var(--text);
  font-size: 14px;
  font-family: inherit;
}
select:focus, textarea:focus, input:focus { outline: 1px solid var(--accent); border-color: var(--accent); }
.grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
.grid-studio {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 20px;
  align-items: start;
}
@media (max-width: 900px) {
  .grid-studio { grid-template-columns: 1fr; }
}
.channel-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  cursor: pointer;
  margin-bottom: 10px;
}
.channel-item.active { border-color: var(--accent); box-shadow: 0 0 0 1px rgba(34,211,238,0.25); }
.avatar {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  object-fit: cover;
  background: #1f2937;
  flex-shrink: 0;
}
.check-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  background: #0d1320;
  border: 1px solid var(--border);
  margin-bottom: 8px;
  font-size: 14px;
}
.check-row.disabled { opacity: 0.5; }
.divider {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 18px 0;
  color: var(--muted);
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}
.divider::before, .divider::after {
  content: "";
  flex: 1;
  height: 1px;
  background: var(--border);
}
.price { font-size: 30px; font-weight: 800; letter-spacing: -0.02em; margin: 10px 0; }
.footer {
  border-top: 1px solid var(--border);
  padding: 20px 24px;
  text-align: center;
  color: var(--muted);
  font-size: 13px;
}
"""


def _shell(title: str, app_name: str, body: str, nav_right: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)} — {html.escape(app_name)}</title>
  <style>{BASE_CSS}</style>
</head>
<body>
  <header class="topbar">
    <a class="brand" href="/">{LOGO_SVG}<span>{html.escape(app_name)}</span></a>
    <nav class="nav-links">
      <a href="/#features" class="muted">Features</a>
      <a href="/#pricing" class="muted">Pricing</a>
      <a href="/terms" class="muted">Terms</a>
      <a href="/privacy" class="muted">Privacy</a>
      {nav_right}
    </nav>
  </header>
  <main class="container">{body}</main>
  <footer class="footer">
    &copy; 2026 Shorts Studio &middot; {html.escape(app_name)} &middot;
    <a href="/terms">Terms of Service</a> &middot;
    <a href="/privacy">Privacy Policy</a> &middot;
    <a href="mailto:support@pingbook.co">support@pingbook.co</a>
  </footer>
</body>
</html>"""


def render_landing(app_name: str, user: dict[str, Any] | None) -> str:
    if user:
        nav_right = '<a class="btn btn-primary" href="/studio">Open Dashboard</a>'
        hero_cta = '<a class="btn btn-primary" href="/studio">Go to Creator Dashboard</a>'
    else:
        nav_right = (
            '<a class="btn" href="/login">Sign In</a>'
            '<a class="btn btn-primary" href="/register">Create Free Account</a>'
        )
        hero_cta = (
            '<a class="btn btn-primary" href="/register">Create Free Account</a>'
            '<a class="btn btn-tiktok" href="/auth/tiktok/login">Continue with TikTok</a>'
            '<a class="btn" href="/login">Sign In</a>'
        )

    body = f"""
    <section class="card" style="padding:40px 32px; margin-bottom:28px;">
      <span class="badge badge-ok">Creator Publishing Platform &middot; Built for Short-Form Video Teams</span>
      <h1 style="font-size:38px; line-height:1.15; margin:16px 0 12px; letter-spacing:-0.025em; max-width:760px;">
        Publish and schedule vertical videos across all your TikTok channels from one studio.
      </h1>
      <p style="max-width:680px; color:var(--muted); font-size:16px; margin-bottom:24px;">
        {html.escape(app_name)} is a creator-first publishing platform for independent creators, media brands, and agencies.
        Sign up in seconds, connect your TikTok accounts via TikTok Login Kit, review live creator permissions and privacy settings,
        and publish directly with zero watermarks using the official TikTok Content Posting API.
      </p>
      <div style="display:flex; gap:12px; flex-wrap:wrap;">
        {hero_cta}
      </div>
    </section>

    <section id="features" style="margin-bottom:32px;">
      <h2 style="margin:0 0 14px;">Everything creators need for compliant TikTok publishing</h2>
      <div class="grid-3">
        <div class="card">
          <h3 style="margin-top:0;">1. Official TikTok Login Kit</h3>
          <p class="muted">Sign in directly with TikTok or connect multiple creator accounts under one Shorts Studio Pro account using OAuth 2.0 with PKCE.</p>
        </div>
        <div class="card">
          <h3 style="margin-top:0;">2. Live Creator Permission Sync</h3>
          <p class="muted">Automatically queries each creator's available privacy options, interaction settings (Comment, Duet, Stitch), and video duration limits before every post.</p>
        </div>
        <div class="card">
          <h3 style="margin-top:0;">3. Direct Post &amp; Scheduled Queue</h3>
          <p class="muted">Upload vertical MP4s directly to TikTok or schedule releases in advance, complete with commercial content disclosures and real-time status tracking.</p>
        </div>
      </div>
    </section>

    <section id="how-it-works" class="card" style="margin-bottom:32px; padding:26px;">
      <h2 style="margin-top:0;">How {html.escape(app_name)} works</h2>
      <div class="grid-3">
        <div>
          <span class="badge">Step 1</span>
          <h4>Create your free account</h4>
          <p class="muted">Register with email and password or click <strong>Continue with TikTok</strong> to create your creator account immediately.</p>
        </div>
        <div>
          <span class="badge">Step 2</span>
          <h4>Connect your TikTok channels</h4>
          <p class="muted">Authorize one or more TikTok accounts via TikTok's official consent screen and view your profile stats and recent videos.</p>
        </div>
        <div>
          <span class="badge">Step 3</span>
          <h4>Configure &amp; publish directly</h4>
          <p class="muted">Pick your video, caption, privacy level, interaction controls, and commercial disclosure, then publish directly or schedule for prime time.</p>
        </div>
      </div>
    </section>

    <section id="pricing" style="margin-bottom:32px;">
      <h2 style="margin:0 0 14px;">Simple, transparent pricing</h2>
      <div class="grid-3">
        <div class="card">
          <span class="badge badge-ok">Starter</span>
          <div class="price">$0 <span class="muted" style="font-size:14px; font-weight:500;">/ month</span></div>
          <p class="muted">For solo creators getting started with direct TikTok publishing.</p>
          <ul class="muted" style="padding-left:18px; margin-bottom:18px;">
            <li>Up to 3 connected TikTok channels</li>
            <li>Direct Post &amp; Inbox Draft delivery</li>
            <li>Live creator info &amp; status tracking</li>
          </ul>
          <a class="btn btn-primary" href="/register" style="width:100%;">Start Free</a>
        </div>
        <div class="card" style="border-color: rgba(34,211,238,0.5);">
          <span class="badge">Pro Creator</span>
          <div class="price">$19 <span class="muted" style="font-size:14px; font-weight:500;">/ month</span></div>
          <p class="muted">For active vertical-video creators managing multiple themed channels.</p>
          <ul class="muted" style="padding-left:18px; margin-bottom:18px;">
            <li>Up to 15 connected TikTok channels</li>
            <li>Automated UTC prime-time scheduling</li>
            <li>Video library sync &amp; priority support</li>
          </ul>
          <a class="btn" href="/register?plan=pro" style="width:100%;">Get Started</a>
        </div>
        <div class="card">
          <span class="badge">Agency</span>
          <div class="price">$49 <span class="muted" style="font-size:14px; font-weight:500;">/ month</span></div>
          <p class="muted">For media studios and agencies operating large multi-channel rosters.</p>
          <ul class="muted" style="padding-left:18px; margin-bottom:18px;">
            <li>Unlimited connected TikTok channels</li>
            <li>API publishing access &amp; batch queues</li>
            <li>Dedicated email support</li>
          </ul>
          <a class="btn" href="/register?plan=agency" style="width:100%;">Create Agency Account</a>
        </div>
      </div>
    </section>
    """
    return _shell("Creator Publishing Platform", app_name, body, nav_right)


def render_login(app_name: str, error: str = "", info: str = "") -> str:
    err_html = f'<div class="alert alert-err">{html.escape(error)}</div>' if error else ""
    info_html = f'<div class="alert alert-ok">{html.escape(info)}</div>' if info else ""
    nav_right = '<a class="btn btn-primary" href="/register">Create Free Account</a>'
    body = f"""
    <div class="card" style="max-width:440px; margin:36px auto; padding:28px;">
      <h2 style="margin-top:0;">Sign in to {html.escape(app_name)}</h2>
      <p class="muted" style="margin-bottom:18px;">Access your connected TikTok channels and creator publishing queue.</p>
      {info_html}
      {err_html}
      <a class="btn btn-tiktok" href="/auth/tiktok/login" style="width:100%;">Continue with TikTok</a>
      <div class="divider">or sign in with email</div>
      <form method="post" action="/login">
        <div style="margin-bottom:14px;">
          <label class="field-label" for="email">Email Address</label>
          <input id="email" name="email" type="email" required autofocus autocomplete="email" placeholder="you@example.com" />
        </div>
        <div style="margin-bottom:16px;">
          <label class="field-label" for="password">Password</label>
          <input id="password" name="password" type="password" required autocomplete="current-password" />
        </div>
        <button class="btn btn-primary" type="submit" style="width:100%;">Sign In</button>
      </form>
      <p class="muted" style="text-align:center; margin:16px 0 0;">
        New to {html.escape(app_name)}? <a href="/register">Create a free account</a>
      </p>
    </div>
    """
    return _shell("Sign In", app_name, body, nav_right)


def render_register(app_name: str, error: str = "", plan: str = "free") -> str:
    err_html = f'<div class="alert alert-err">{html.escape(error)}</div>' if error else ""
    nav_right = '<a class="btn" href="/login">Sign In</a>'
    body = f"""
    <div class="card" style="max-width:460px; margin:36px auto; padding:28px;">
      <h2 style="margin-top:0;">Create your free {html.escape(app_name)} account</h2>
      <p class="muted" style="margin-bottom:18px;">Start connecting TikTok channels and publishing vertical videos in minutes.</p>
      {err_html}
      <a class="btn btn-tiktok" href="/auth/tiktok/login" style="width:100%;">Continue with TikTok</a>
      <div class="divider">or register with email</div>
      <form method="post" action="/register">
        <input type="hidden" name="plan" value="{html.escape(plan)}" />
        <div style="margin-bottom:14px;">
          <label class="field-label" for="name">Full Name or Creator Name</label>
          <input id="name" name="name" type="text" required autofocus placeholder="Alex Rivera" />
        </div>
        <div style="margin-bottom:14px;">
          <label class="field-label" for="email">Email Address</label>
          <input id="email" name="email" type="email" required autocomplete="email" placeholder="alex@example.com" />
        </div>
        <div style="margin-bottom:16px;">
          <label class="field-label" for="password">Password (minimum 8 characters)</label>
          <input id="password" name="password" type="password" required minlength="8" autocomplete="new-password" />
        </div>
        <button class="btn btn-primary" type="submit" style="width:100%;">Create Free Account</button>
      </form>
      <p class="muted" style="text-align:center; margin:14px 0 0; font-size:12px;">
        By creating an account, you agree to our <a href="/terms">Terms of Service</a> and <a href="/privacy">Privacy Policy</a>.
      </p>
      <p class="muted" style="text-align:center; margin:10px 0 0;">
        Already have an account? <a href="/login">Sign in</a>
      </p>
    </div>
    """
    return _shell("Create Account", app_name, body, nav_right)


def render_terms(app_name: str, base_url: str) -> str:
    body = f"""
    <article class="card" style="max-width:820px; margin:0 auto; padding:32px;">
      <h1 style="margin-top:0;">Terms of Service</h1>
      <p class="muted">Last updated: December 24, 2026 &middot; {html.escape(app_name)} ({html.escape(base_url)})</p>
      <h3>1. Service Description</h3>
      <p>{html.escape(app_name)} is a public multi-user creator publishing platform operated by Shorts Studio that enables registered creators, brands, and agencies to connect their TikTok accounts via TikTok Login Kit and publish original short-form videos via the official TikTok Content Posting API.</p>
      <h3>2. User Accounts &amp; Creator Authorization</h3>
      <p>Users may register with an email address and password or sign in via TikTok Login Kit. Each user account has its own isolated dashboard. Users explicitly authorize every TikTok channel through TikTok's official OAuth 2.0 consent screen and retain full control over video captions, privacy visibility, comment/duet/stitch permissions, and commercial content disclosures before every post.</p>
      <h3>3. Content Ownership &amp; TikTok Policies</h3>
      <p>Creators retain all intellectual property rights to videos uploaded through {html.escape(app_name)}. All content posted to TikTok must comply with TikTok's Terms of Service, Community Guidelines, Music Usage Confirmation, and Branded Content Policy.</p>
      <h3>4. Account Disconnection &amp; Termination</h3>
      <p>Users may disconnect any connected TikTok account at any time from their dashboard or revoke access directly from TikTok account settings. Disconnecting immediately deletes stored OAuth tokens.</p>
      <h3>5. Contact</h3>
      <p>For support or legal inquiries regarding {html.escape(app_name)}, contact: <a href="mailto:support@pingbook.co">support@pingbook.co</a>.</p>
    </article>
    """
    return _shell("Terms of Service", app_name, body)


def render_privacy(app_name: str, base_url: str) -> str:
    body = f"""
    <article class="card" style="max-width:820px; margin:0 auto; padding:32px;">
      <h1 style="margin-top:0;">Privacy Policy</h1>
      <p class="muted">Last updated: December 24, 2026 &middot; {html.escape(app_name)} ({html.escape(base_url)})</p>
      <h3>1. Data We Collect</h3>
      <p>When you register for {html.escape(app_name)}, we store your name, email address, and salted password hash. When you connect a TikTok account via Login Kit, we request only the permissions you approve: basic profile details (<code>open_id</code>, display name, username, avatar URL), public profile statistics (follower, like, and video counts), recent video metadata (<code>video.list</code>), and video publishing permissions (<code>video.publish</code>, <code>video.upload</code>).</p>
      <h3>2. How We Use Your Data</h3>
      <p>Your account and TikTok creator-info data are isolated to your user account and used solely to display your connected channels, enforce your TikTok privacy and interaction settings, and upload videos you explicitly select and configure.</p>
      <h3>3. Storage, Retention &amp; Deletion</h3>
      <p>OAuth access and refresh tokens are stored privately solely to maintain your authorized connection. Uploaded video files are transmitted directly to TikTok's official upload endpoints and automatically removed from temporary storage immediately after transfer. Clicking <strong>Disconnect</strong> permanently deletes your channel's OAuth tokens.</p>
      <h3>4. Data Sharing</h3>
      <p>We do not sell, rent, or transfer user or TikTok data to any third parties, advertisers, or external platforms.</p>
      <h3>5. Contact</h3>
      <p>For privacy or data deletion requests, contact: <a href="mailto:support@pingbook.co">support@pingbook.co</a>.</p>
    </article>
    """
    return _shell("Privacy Policy", app_name, body)


def render_studio(
    app_name: str,
    user: dict[str, Any],
    accounts: list[dict[str, Any]],
    jobs: list[dict[str, Any]],
    selected_open_id: str,
    flash_ok: str = "",
    flash_err: str = "",
) -> str:
    user_label = html.escape(user.get("name") or user.get("email") or "Creator")
    nav_right = f"""
      <span class="badge">{user_label}</span>
      <a class="btn btn-primary" href="/auth/tiktok/login">+ Connect TikTok Channel</a>
      <form method="post" action="/logout" style="margin:0;">
        <button class="btn" type="submit">Sign Out</button>
      </form>
    """

    alerts = ""
    if flash_ok:
        alerts += f'<div class="alert alert-ok">{html.escape(flash_ok)}</div>'
    if flash_err:
        alerts += f'<div class="alert alert-err">{html.escape(flash_err)}</div>'

    if accounts:
        channels_html = ""
        for acc in accounts:
            oid = acc["open_id"]
            active = "active" if oid == selected_open_id else ""
            uname = f"@{acc['username']}" if acc.get("username") else oid[:12]
            avatar = html.escape(acc.get("avatar_url") or "")
            img = f'<img class="avatar" src="{avatar}" alt="" />' if avatar else '<div class="avatar"></div>'
            channels_html += f"""
            <div class="channel-item {active}" onclick="window.location='/studio?account={html.escape(oid)}'">
              {img}
              <div style="min-width:0; flex:1;">
                <div style="font-weight:700; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(acc.get('display_name') or uname)}</div>
                <div class="muted">{html.escape(uname)} &middot; {int(acc.get('follower_count') or 0):,} followers</div>
              </div>
            </div>
            """
    else:
        channels_html = """
        <div class="alert">
          No TikTok channels connected yet. Click <strong>+ Connect TikTok Channel</strong> above to authorize your first TikTok account via Login Kit.
        </div>
        """

    selected_acc = next((a for a in accounts if a["open_id"] == selected_open_id), None)

    if selected_acc:
        sel_oid = html.escape(selected_acc["open_id"])
        sel_name = html.escape(selected_acc.get("display_name") or selected_acc.get("username") or sel_oid)
        sel_handle = html.escape(f"@{selected_acc['username']}" if selected_acc.get("username") else sel_oid)
        sel_avatar = html.escape(selected_acc.get("avatar_url") or "")
        sel_img = f'<img class="avatar" src="{sel_avatar}" alt="" />' if sel_avatar else '<div class="avatar"></div>'
        main_panel = f"""
        <div class="card" style="margin-bottom:20px;">
          <div style="display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; margin-bottom:16px; padding-bottom:14px; border-bottom:1px solid var(--border);">
            <div style="display:flex; align-items:center; gap:12px;">
              {sel_img}
              <div>
                <div style="font-size:17px; font-weight:700;">{sel_name}</div>
                <div class="muted">Posting to TikTok account <strong>{sel_handle}</strong> &middot; {int(selected_acc.get('video_count') or 0)} videos &middot; {int(selected_acc.get('likes_count') or 0):,} likes</div>
              </div>
            </div>
            <div style="display:flex; gap:8px;">
              <form method="post" action="/studio/accounts/{sel_oid}/refresh" style="margin:0;">
                <button class="btn" type="submit">Refresh Profile</button>
              </form>
              <form method="post" action="/studio/accounts/{sel_oid}/disconnect" style="margin:0;" onsubmit="return confirm('Disconnect this TikTok channel?');">
                <button class="btn btn-danger" type="submit">Disconnect</button>
              </form>
            </div>
          </div>

          <div id="creator-info-status" class="alert">Loading live TikTok creator permissions via <code>creator_info/query</code>&hellip;</div>

          <form id="publish-form" enctype="multipart/form-data">
            <input type="hidden" name="open_id" value="{sel_oid}" />

            <div style="margin-bottom:14px;">
              <label class="field-label" for="video-file">1. Select Video (MP4 / Vertical 9:16)</label>
              <input id="video-file" name="video" type="file" accept="video/mp4,video/quicktime,video/webm" required />
              <div id="video-meta" class="muted" style="margin-top:6px;">No video selected yet.</div>
              <video id="video-preview" controls style="display:none; max-height:240px; border-radius:10px; margin-top:10px; background:#000;"></video>
            </div>

            <div style="margin-bottom:14px;">
              <label class="field-label" for="title">2. Caption / Title</label>
              <textarea id="title" name="title" rows="3" maxlength="2200" placeholder="Write your TikTok caption and hashtags..." required></textarea>
              <div class="muted" style="text-align:right;"><span id="title-count">0</span> / 2200</div>
            </div>

            <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:14px;">
              <div>
                <label class="field-label" for="privacy-level">3. Who can view this video? (Required)</label>
                <select id="privacy-level" name="privacy_level" required>
                  <option value="" selected disabled>-- Select privacy level --</option>
                </select>
                <div id="privacy-hint" class="muted" style="margin-top:4px;">Options loaded live from your TikTok account.</div>
              </div>
              <div>
                <label class="field-label" for="publish-mode">Publish Method</label>
                <select id="publish-mode" name="mode">
                  <option value="direct" selected>Direct Post to TikTok</option>
                  <option value="inbox">Send as Draft to TikTok Inbox</option>
                </select>
                <div class="muted" style="margin-top:4px;">Optional schedule (leave blank to post now):</div>
                <input id="publish-at" name="publish_at" type="datetime-local" style="margin-top:4px;" />
              </div>
            </div>

            <div style="margin-bottom:14px;">
              <label class="field-label">4. Allow users to (all off by default per TikTok guidelines)</label>
              <label class="check-row" id="row-comment">
                <input type="checkbox" id="allow-comment" name="allow_comment" value="true" />
                <span>Allow Comment</span>
              </label>
              <label class="check-row" id="row-duet">
                <input type="checkbox" id="allow-duet" name="allow_duet" value="true" />
                <span>Allow Duet</span>
              </label>
              <label class="check-row" id="row-stitch">
                <input type="checkbox" id="allow-stitch" name="allow_stitch" value="true" />
                <span>Allow Stitch</span>
              </label>
            </div>

            <div style="margin-bottom:16px; padding:14px; border:1px solid var(--border); border-radius:10px; background:#0d1320;">
              <label style="display:flex; align-items:center; justify-content:space-between; cursor:pointer; font-weight:600; font-size:14px;">
                <span>5. Disclose commercial content</span>
                <input type="checkbox" id="commercial-toggle" />
              </label>
              <div class="muted" style="margin-top:4px;">Turn on if this video promotes yourself, a brand, product, or service.</div>
              <div id="commercial-options" style="display:none; margin-top:12px;">
                <label class="check-row">
                  <input type="checkbox" id="brand-organic" name="brand_organic_toggle" value="true" />
                  <span><strong>Your Brand</strong> &mdash; You are promoting yourself or your own business.</span>
                </label>
                <label class="check-row">
                  <input type="checkbox" id="brand-content" name="brand_content_toggle" value="true" />
                  <span><strong>Branded Content</strong> &mdash; You are promoting another brand or third party.</span>
                </label>
                <div id="commercial-label-preview" class="muted" style="margin-top:6px;"></div>
              </div>
            </div>

            <div id="declaration-box" class="alert" style="font-size:13px;">
              By posting, you agree to TikTok's
              <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.
            </div>

            <div style="display:flex; align-items:center; gap:12px; flex-wrap:wrap;">
              <button id="submit-btn" class="btn btn-primary" type="submit" disabled>Post to TikTok</button>
              <span id="submit-hint" class="muted">Select a video, caption, and privacy level to enable posting.</span>
            </div>
          </form>

          <div id="publish-result" style="display:none; margin-top:16px;"></div>
        </div>

        <div class="card" style="margin-bottom:20px;">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">
            <h3 style="margin:0;">Recent TikTok Videos (<code>video.list</code>)</h3>
            <button class="btn" type="button" onclick="loadRecentVideos()">Reload Videos</button>
          </div>
          <div id="recent-videos" class="muted">Loading recent videos&hellip;</div>
        </div>
        """
    else:
        main_panel = """
        <div class="card" style="padding:36px; text-align:center;">
          <h2 style="margin-top:0;">Connect a TikTok Account to Start Publishing</h2>
          <p class="muted" style="max-width:520px; margin:0 auto 20px;">
            Authorize one or more TikTok creator channels using TikTok Login Kit. Each channel gets its own live creator settings, privacy controls, and direct publishing queue.
          </p>
          <a class="btn btn-primary" href="/auth/tiktok/login">+ Connect TikTok Channel</a>
        </div>
        """

    jobs_rows = ""
    for j in jobs:
        jid = html.escape(j.get("id") or "")
        st = j.get("status") or "unknown"
        cls = "badge-ok" if st in ("submitted", "published") else ("badge-err" if st == "failed" else "badge-warn")
        tt_st = html.escape(j.get("tiktok_status") or "-")
        err = f'<div class="muted" style="color:var(--err); margin-top:4px; word-break:break-word;">{html.escape(j["error"])}</div>' if j.get("error") else ""
        jobs_rows += f"""
        <div style="padding:10px 12px; border:1px solid var(--border); border-radius:9px; margin-bottom:8px; background:#0d1320;">
          <div style="display:flex; justify-content:space-between; gap:8px; align-items:center; flex-wrap:wrap;">
            <strong>{html.escape(j.get('title','')[:64])}</strong>
            <span class="badge {cls}">{html.escape(st)} &middot; {tt_st}</span>
          </div>
          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px;">
            <span class="muted">@{html.escape(j.get('username') or j.get('open_id','')[:10])} &middot; {html.escape(j.get('privacy_level',''))} &middot; {html.escape(j.get('mode','direct'))}</span>
            <form method="post" action="/studio/jobs/{jid}/delete" style="margin:0;">
              <button class="btn btn-sm" type="submit" title="Remove from list">&times;</button>
            </form>
          </div>
          {err}
        </div>
        """
    if not jobs_rows:
        jobs_rows = '<div class="muted">No publish jobs yet.</div>'

    script = ""
    if selected_acc:
        script = f"""
        <script>
        const SELECTED_OPEN_ID = {json.dumps(selected_acc["open_id"])};
        let creatorInfo = null;
        let selectedVideoDuration = 0;

        const PRIVACY_LABELS = {{
          PUBLIC_TO_EVERYONE: "Public to everyone",
          MUTUAL_FOLLOW_FRIENDS: "Friends (mutual followers)",
          FOLLOWER_OF_CREATOR: "Followers only",
          SELF_ONLY: "Only me (Private)"
        }};

        function updateFormValidity() {{
          const btn = document.getElementById("submit-btn");
          const hint = document.getElementById("submit-hint");
          const fileInput = document.getElementById("video-file");
          const titleVal = document.getElementById("title").value.trim();
          const privacyVal = document.getElementById("privacy-level").value;
          const modeVal = document.getElementById("publish-mode").value;
          const commercialOn = document.getElementById("commercial-toggle").checked;
          const organicOn = document.getElementById("brand-organic").checked;
          const brandedOn = document.getElementById("brand-content").checked;

          const decl = document.getElementById("declaration-box");
          if (commercialOn && brandedOn) {{
            decl.innerHTML = 'By posting, you agree to TikTok\\'s <a href="https://www.tiktok.com/legal/page/global/bc-policy/en" target="_blank" rel="noopener">Branded Content Policy</a> and <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.';
          }} else {{
            decl.innerHTML = 'By posting, you agree to TikTok\\'s <a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">Music Usage Confirmation</a>.';
          }}

          const selfOpt = document.querySelector('#privacy-level option[value="SELF_ONLY"]');
          if (selfOpt) {{
            selfOpt.disabled = commercialOn && brandedOn;
            selfOpt.textContent = (commercialOn && brandedOn)
              ? "Only me (Private) — unavailable for Branded Content"
              : PRIVACY_LABELS.SELF_ONLY;
            if (commercialOn && brandedOn && privacyVal === "SELF_ONLY") {{
              document.getElementById("privacy-level").value = "";
            }}
          }}

          const lbl = document.getElementById("commercial-label-preview");
          if (commercialOn) {{
            if (brandedOn) {{
              lbl.textContent = "Your video will be labeled as 'Paid partnership'.";
            }} else if (organicOn) {{
              lbl.textContent = "Your video will be labeled as 'Promotional content'.";
            }} else {{
              lbl.textContent = "You need to select 'Your Brand' or 'Branded Content' to indicate commercial content.";
            }}
          }}

          let reason = "";
          if (!fileInput.files || !fileInput.files.length) reason = "Select a video file first.";
          else if (creatorInfo && creatorInfo.max_video_post_duration_sec && selectedVideoDuration > creatorInfo.max_video_post_duration_sec) {{
            reason = `Video duration (${{Math.round(selectedVideoDuration)}}s) exceeds creator limit (${{creatorInfo.max_video_post_duration_sec}}s).`;
          }}
          else if (!titleVal) reason = "Enter a video caption / title.";
          else if (modeVal === "direct" && !document.getElementById("privacy-level").value) reason = "Select a privacy level (no default is pre-selected).";
          else if (commercialOn && !organicOn && !brandedOn) reason = "Select 'Your Brand' or 'Branded Content' when commercial disclosure is enabled.";

          btn.disabled = Boolean(reason);
          hint.textContent = reason || "Ready to submit directly to TikTok Content Posting API.";
        }}

        async function loadCreatorInfo() {{
          const box = document.getElementById("creator-info-status");
          try {{
            const resp = await fetch(`/studio/accounts/${{encodeURIComponent(SELECTED_OPEN_ID)}}/creator-info`);
            const data = await resp.json();
            if (!resp.ok) throw new Error(data.detail || "Failed to load creator info");
            creatorInfo = data;
            const nick = data.creator_nickname || data.creator_username || SELECTED_OPEN_ID;
            const maxSec = data.max_video_post_duration_sec || 600;
            box.className = "alert alert-ok";
            box.textContent = `Live TikTok creator info loaded for ${{nick}} — max video duration: ${{maxSec}}s.`;

            const sel = document.getElementById("privacy-level");
            sel.innerHTML = '<option value="" selected disabled>-- Select privacy level --</option>';
            const opts = Array.isArray(data.privacy_level_options) && data.privacy_level_options.length
              ? data.privacy_level_options
              : ["SELF_ONLY"];
            for (const opt of opts) {{
              const el = document.createElement("option");
              el.value = opt;
              el.textContent = PRIVACY_LABELS[opt] || opt;
              sel.appendChild(el);
            }}

            const toggleMap = [
              ["allow-comment", "row-comment", Boolean(data.comment_disabled)],
              ["allow-duet", "row-duet", Boolean(data.duet_disabled)],
              ["allow-stitch", "row-stitch", Boolean(data.stitch_disabled)],
            ];
            for (const [id, rowId, isDisabled] of toggleMap) {{
              const cb = document.getElementById(id);
              const row = document.getElementById(rowId);
              cb.checked = false;
              cb.disabled = isDisabled;
              row.classList.toggle("disabled", isDisabled);
            }}
          }} catch (err) {{
            box.className = "alert alert-warn";
            box.textContent = `Could not query live creator info: ${{err.message}}`;
          }}
          updateFormValidity();
        }}

        async function loadRecentVideos() {{
          const el = document.getElementById("recent-videos");
          el.textContent = "Loading recent videos...";
          try {{
            const resp = await fetch(`/studio/accounts/${{encodeURIComponent(SELECTED_OPEN_ID)}}/videos`);
            const data = await resp.json();
            if (!resp.ok) throw new Error(data.detail || "Failed to load videos");
            const vids = data.videos || [];
            if (!vids.length) {{
              el.textContent = "No videos returned for this TikTok account yet.";
              return;
            }}
            el.innerHTML = '<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(180px,1fr)); gap:12px;">' +
              vids.map(v => `
                <div style="border:1px solid var(--border); border-radius:10px; overflow:hidden; background:#0d1320;">
                  ${{v.cover_image_url ? `<img src="${{v.cover_image_url}}" style="width:100%; height:140px; object-fit:cover; display:block;" />` : ""}}
                  <div style="padding:10px;">
                    <div style="font-size:13px; font-weight:600; margin-bottom:4px;">${{(v.title || "Untitled video").slice(0, 56)}}</div>
                    <div class="muted">${{v.view_count || 0}} views &middot; ${{v.like_count || 0}} likes</div>
                  </div>
                </div>
              `).join("") + '</div>';
          }} catch (err) {{
            el.textContent = `Could not load videos: ${{err.message}}`;
          }}
        }}

        document.getElementById("title").addEventListener("input", e => {{
          document.getElementById("title-count").textContent = String(e.target.value.length);
          updateFormValidity();
        }});
        document.getElementById("privacy-level").addEventListener("change", updateFormValidity);
        document.getElementById("publish-mode").addEventListener("change", updateFormValidity);
        document.getElementById("commercial-toggle").addEventListener("change", e => {{
          document.getElementById("commercial-options").style.display = e.target.checked ? "block" : "none";
          if (!e.target.checked) {{
            document.getElementById("brand-organic").checked = false;
            document.getElementById("brand-content").checked = false;
          }}
          updateFormValidity();
        }});
        document.getElementById("brand-organic").addEventListener("change", updateFormValidity);
        document.getElementById("brand-content").addEventListener("change", updateFormValidity);

        document.getElementById("video-file").addEventListener("change", e => {{
          const file = e.target.files && e.target.files[0];
          const meta = document.getElementById("video-meta");
          const preview = document.getElementById("video-preview");
          selectedVideoDuration = 0;
          if (!file) {{
            meta.textContent = "No video selected yet.";
            preview.style.display = "none";
            updateFormValidity();
            return;
          }}
          const mb = (file.size / (1024 * 1024)).toFixed(2);
          meta.textContent = `${{file.name}} (${{mb}} MB) — reading duration...`;
          const url = URL.createObjectURL(file);
          preview.src = url;
          preview.style.display = "block";
          preview.onloadedmetadata = () => {{
            selectedVideoDuration = preview.duration || 0;
            meta.textContent = `${{file.name}} (${{mb}} MB, ${{selectedVideoDuration.toFixed(1)}}s)`;
            updateFormValidity();
          }};
          updateFormValidity();
        }});

        async function pollJobStatus(jobId) {{
          const out = document.getElementById("publish-result");
          for (let i = 0; i < 15; i++) {{
            await new Promise(r => setTimeout(r, 3000));
            const resp = await fetch(`/studio/jobs/${{encodeURIComponent(jobId)}}/status`);
            if (!resp.ok) break;
            const data = await resp.json();
            const ttStatus = (data.tiktok && data.tiktok.status) || data.job.tiktok_status || data.job.status;
            out.innerHTML = `<div class="alert alert-ok"><strong>Submitted to TikTok</strong> (publish_id: <code>${{data.job.tiktok_publish_id || "-"}}</code>) &mdash; Status: <strong>${{ttStatus}}</strong>.<br><span class="muted">TikTok may take a few minutes to process and display your video on your profile or inbox.</span></div>`;
            if (ttStatus === "PUBLISH_COMPLETE" || ttStatus === "SEND_TO_USER_INBOX" || ttStatus === "FAILED") break;
          }}
        }}

        document.getElementById("publish-form").addEventListener("submit", async e => {{
          e.preventDefault();
          const btn = document.getElementById("submit-btn");
          const out = document.getElementById("publish-result");
          btn.disabled = true;
          btn.textContent = "Uploading to TikTok...";
          out.style.display = "block";
          out.innerHTML = '<div class="alert">Uploading video via TikTok Content Posting API&hellip;</div>';
          try {{
            const fd = new FormData(e.target);
            const dtInput = document.getElementById("publish-at").value;
            if (dtInput) {{
              fd.set("publish_at", new Date(dtInput).toISOString());
            }} else {{
              fd.delete("publish_at");
            }}
            const resp = await fetch("/studio/publish", {{ method: "POST", body: fd }});
            const data = await resp.json();
            if (!resp.ok) throw new Error(data.detail || "Publish failed");
            if (data.status === "scheduled") {{
              out.innerHTML = `<div class="alert alert-ok"><strong>Scheduled</strong> (Job ID: <code>${{data.id}}</code>). The video will automatically upload to TikTok at the scheduled time.</div>`;
            }} else {{
              out.innerHTML = `<div class="alert alert-ok"><strong>Uploaded to TikTok!</strong> Publish ID: <code>${{data.tiktok_publish_id}}</code>. Checking live processing status&hellip;</div>`;
              pollJobStatus(data.id);
            }}
          }} catch (err) {{
            out.innerHTML = `<div class="alert alert-err"><strong>Publish Error:</strong> ${{err.message}}</div>`;
          }} finally {{
            btn.textContent = "Post to TikTok";
            updateFormValidity();
          }}
        }});

        loadCreatorInfo();
        loadRecentVideos();
        </script>
        """

    body = f"""
    {alerts}
    <div class="grid-studio">
      <aside>
        <div class="card" style="margin-bottom:16px;">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">
            <h3 style="margin:0;">Connected Channels ({len(accounts)})</h3>
          </div>
          {channels_html}
        </div>
        <div class="card">
          <h3 style="margin-top:0;">Publishing Queue &amp; History</h3>
          {jobs_rows}
        </div>
      </aside>
      <section>{main_panel}</section>
    </div>
    {script}
    """
    return _shell("Dashboard", app_name, body, nav_right)
