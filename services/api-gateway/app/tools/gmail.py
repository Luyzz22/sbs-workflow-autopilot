from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from .types import ToolContext, JsonObject

TOOL_NAME = "tool.gmail"
DEFAULT_SCOPES = ("https://www.googleapis.com/auth/gmail.readonly",)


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


def _parse_scopes(value: Any) -> List[str]:
    if value is None:
        return list(DEFAULT_SCOPES)
    if isinstance(value, str):
        scopes = [s.strip() for s in value.split(",") if s.strip()]
        return scopes or list(DEFAULT_SCOPES)
    if isinstance(value, list):
        scopes = [str(s).strip() for s in value if str(s).strip()]
        return scopes or list(DEFAULT_SCOPES)
    return list(DEFAULT_SCOPES)


def execute(request_json: JsonObject, ctx: ToolContext) -> JsonObject:
    """
    DEV/MVP read-only Gmail tool:
      - lists latest messages and returns selected metadata headers.

    Inputs (all optional, via request_json):
      - max_results: int (default 5)
      - query: str (Gmail search query)
      - scopes: list[str] or comma-separated str (default gmail.readonly)

    Token loading:
      - env GMAIL_TOKEN_PATH, or token.json in cwd / services/api-gateway / repo root
    """
    # Lazy import to avoid hard dependency at module import time.
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
    except Exception as e:
        return {
            "ok": False,
            "tool": TOOL_NAME,
            "error": "dependency_import_failed",
            "detail": str(e),
        }

    req = request_json or {}

    try:
        max_results = int(req.get("max_results", 5))
    except Exception:
        max_results = 5

    query = str(req.get("query", "")).strip() or None
    scopes = _parse_scopes(req.get("scopes"))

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

        return {"ok": True, "tool": TOOL_NAME, "count": len(out), "messages": out}

    except FileNotFoundError as e:
        return {"ok": False, "tool": TOOL_NAME, "error": "token_not_found", "detail": str(e)}
    except HttpError as e:
        return {"ok": False, "tool": TOOL_NAME, "error": "gmail_http_error", "detail": str(e)}
    except Exception as e:
        return {"ok": False, "tool": TOOL_NAME, "error": "unexpected_error", "detail": str(e)}
