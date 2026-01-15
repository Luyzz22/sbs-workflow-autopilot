from __future__ import annotations

import os
import base64
from pathlib import Path
from typing import Any, Dict, List

from email.message import EmailMessage

from .types import ToolContext, JsonObject

TOOL_NAME = "tool.gmail"

# Least-privilege defaults:
READONLY_SCOPES = ("https://www.googleapis.com/auth/gmail.readonly",)
SEND_SCOPES = ("https://www.googleapis.com/auth/gmail.send",)

# Hard safety gate: sending is disabled unless explicitly enabled.
ENV_ENABLE_SEND = "ENABLE_GMAIL_SEND"


def _resolve_token_path() -> Path:
    env_path = os.environ.get("GMAIL_TOKEN_PATH", "").strip()
    candidates: List[Path] = []

    if env_path:
        candidates.append(Path(env_path).expanduser())

    # Common dev fallbacks (gitignored)
    candidates.extend(
        [
            Path.cwd() / "token.json",
            # .../services/api-gateway/token.json
            Path(__file__).resolve().parents[2] / "token.json",
            # repo root token.json (fallback)
            Path(__file__).resolve().parents[4] / "token.json",
        ]
    )

    for p in candidates:
        try:
            if p.is_file():
                return p
        except OSError:
            continue

    raise FileNotFoundError(
        "Gmail token file not found. Set GMAIL_TOKEN_PATH or place token.json in the working directory, "
        "services/api-gateway/, or repo root."
    )


def _parse_scopes(value: Any, *, action: str) -> List[str]:
    # Default: readonly for list.
    default = list(READONLY_SCOPES)

    if value is None:
        return default

    if isinstance(value, str):
        scopes = [s.strip() for s in value.split(",") if s.strip()]
        return scopes or default

    if isinstance(value, list):
        scopes = [str(s).strip() for s in value if str(s).strip()]
        return scopes or default

    return default


def _build_raw_email(*, to: str, subject: str, body: str, cc: str | None = None, bcc: str | None = None) -> str:
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    if cc:
        msg["Cc"] = cc
    if bcc:
        msg["Bcc"] = bcc
    msg.set_content(body)

    raw_bytes = msg.as_bytes()
    return base64.urlsafe_b64encode(raw_bytes).decode("utf-8")


def execute(request_json: JsonObject, ctx: ToolContext) -> JsonObject:
    """
    DEV/MVP Gmail tool:
      - action=list (default): lists latest messages and returns selected metadata headers
      - action=send (optional): sends a plaintext email (hard-gated by env + scopes)

    Inputs (via request_json):
      - action: "list" | "send" (default "list")
      - max_results: int (default 5)          [list]
      - query: str (Gmail search query)       [list]
      - scopes: list[str] or comma-separated  [both]
      - to: str                               [send]
      - subject: str                          [send]
      - body: str                             [send]
      - cc: str (optional)                    [send]
      - bcc: str (optional)                   [send]

    Token loading:
      - env GMAIL_TOKEN_PATH, or token.json in cwd / services/api-gateway / repo root

    Safety:
      - Sending requires ENV_ENABLE_SEND=1 and an explicit send scope in `scopes`.
    """
    # Lazy import to avoid hard dependency at module import time.
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
    except Exception as e:
        return {"ok": False, "tool": TOOL_NAME, "error": "dependency_import_failed", "detail": str(e)}

    req = request_json or {}
    action = str(req.get("action", "list")).strip().lower() or "list"

    scopes = _parse_scopes(req.get("scopes"), action=action)

    try:
        token_path = _resolve_token_path()
        creds = Credentials.from_authorized_user_file(str(token_path), scopes=scopes)

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            try:
                token_path.write_text(creds.to_json(), encoding="utf-8")
            except OSError:
                pass

        service = build("gmail", "v1", credentials=creds, cache_discovery=False)

        if action == "send":
            if os.getenv(ENV_ENABLE_SEND) != "1":
                return {
                    "ok": False,
                    "tool": TOOL_NAME,
                    "error": "send_disabled",
                    "detail": f"Sending is disabled. Set {ENV_ENABLE_SEND}=1 to allow action=send.",
                }

            # Require explicit send scope (least privilege; avoid silently escalating scopes).
            if not any(s in set(scopes) for s in SEND_SCOPES):
                return {
                    "ok": False,
                    "tool": TOOL_NAME,
                    "error": "missing_send_scope",
                    "detail": f"action=send requires one of scopes={list(SEND_SCOPES)}",
                }

            to = str(req.get("to", "")).strip()
            subject = str(req.get("subject", "")).strip()
            body = str(req.get("body", "")).strip()
            cc = str(req.get("cc", "")).strip() or None
            bcc = str(req.get("bcc", "")).strip() or None

            if not to or not subject or not body:
                return {
                    "ok": False,
                    "tool": TOOL_NAME,
                    "error": "invalid_send_request",
                    "detail": "Missing required fields for send: to, subject, body",
                }

            raw = _build_raw_email(to=to, subject=subject, body=body, cc=cc, bcc=bcc)
            resp = service.users().messages().send(userId="me", body={"raw": raw}).execute()
            return {
                "ok": True,
                "tool": TOOL_NAME,
                "action": "send",
                "id": resp.get("id"),
                "threadId": resp.get("threadId"),
                "labelIds": resp.get("labelIds"),
            }

        # Default: list (read-only)
        try:
            max_results = int(req.get("max_results", 5))
        except Exception:
            max_results = 5
        query = str(req.get("query", "")).strip() or None

        list_kwargs: Dict[str, Any] = {"userId": "me", "maxResults": max_results}
        if query:
            list_kwargs["q"] = query

        resp = service.users().messages().list(**list_kwargs).execute()
        msgs = resp.get("messages", []) or []

        out: List[Dict[str, Any]] = []
        for m in msgs:
            mid = m.get("id")
            if not mid:
                continue

            meta = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=mid,
                    format="metadata",
                    metadataHeaders=["From", "To", "Subject", "Date", "Message-Id"],
                )
                .execute()
            )

            headers_list = meta.get("payload", {}).get("headers", []) or []
            headers = {
                h.get("name"): h.get("value")
                for h in headers_list
                if isinstance(h, dict) and h.get("name") and h.get("value")
            }

            out.append(
                {
                    "id": meta.get("id"),
                    "threadId": meta.get("threadId"),
                    "headers": headers,
                    "snippet": meta.get("snippet"),
                }
            )

        return {"ok": True, "tool": TOOL_NAME, "action": "list", "count": len(out), "messages": out}

    except FileNotFoundError as e:
        return {"ok": False, "tool": TOOL_NAME, "error": "token_not_found", "detail": str(e)}
    except HttpError as e:
        return {"ok": False, "tool": TOOL_NAME, "error": "gmail_http_error", "detail": str(e)}
    except Exception as e:
        return {"ok": False, "tool": TOOL_NAME, "error": "unexpected_error", "detail": str(e)}
