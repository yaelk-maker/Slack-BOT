#!/usr/bin/env python3
"""Slack bot for routine Claude Code task notifications.

Posts messages to Slack using either a bot token (chat.postMessage) or an
incoming webhook URL. Can be invoked directly from the CLI or wired up as a
Claude Code hook command (with --event).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request


SLACK_POST_URL = "https://slack.com/api/chat.postMessage"


def _post_json(url: str, payload: dict, headers: dict) -> bytes:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.read()


def send_via_bot_token(token: str, channel: str, text: str) -> tuple[bool, str]:
    try:
        raw = _post_json(
            SLACK_POST_URL,
            {"channel": channel, "text": text},
            {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
        )
    except urllib.error.URLError as exc:
        return False, f"network error: {exc}"
    try:
        body = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        return False, "invalid response from Slack"
    if not body.get("ok"):
        return False, f"slack error: {body.get('error', 'unknown')}"
    return True, "ok"


def send_via_webhook(webhook_url: str, text: str) -> tuple[bool, str]:
    try:
        _post_json(webhook_url, {"text": text}, {"Content-Type": "application/json"})
    except urllib.error.URLError as exc:
        return False, f"network error: {exc}"
    return True, "ok"


def send(text: str, channel: str | None = None) -> tuple[bool, str]:
    token = os.environ.get("SLACK_BOT_TOKEN")
    webhook = os.environ.get("SLACK_WEBHOOK_URL")
    channel = channel or os.environ.get("SLACK_CHANNEL")

    if token and channel:
        return send_via_bot_token(token, channel, text)
    if webhook:
        return send_via_webhook(webhook, text)
    return False, (
        "missing credentials: set SLACK_BOT_TOKEN + SLACK_CHANNEL, "
        "or SLACK_WEBHOOK_URL"
    )


def read_hook_payload() -> dict:
    if sys.stdin.isatty():
        return {}
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def format_event(event: str, payload: dict) -> str:
    cwd = payload.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR", "")
    project = os.path.basename(cwd.rstrip("/")) if cwd else "project"
    session_id = (payload.get("session_id") or "")[:8]

    header = f"[Claude Code • {project}"
    if session_id:
        header += f" • {session_id}"
    header += "]"

    if event == "SessionStart":
        source = payload.get("source")
        suffix = f" ({source})" if source else ""
        return f"{header} :rocket: Session started{suffix}."
    if event == "Stop":
        return f"{header} :white_check_mark: Task completed."
    if event == "SubagentStop":
        return f"{header} :robot_face: Subagent finished."
    if event == "Notification":
        message = payload.get("message") or "Claude needs your input."
        return f"{header} :bell: {message}"
    if event == "PreCompact":
        trigger = payload.get("trigger", "auto")
        return f"{header} :scroll: Context compaction ({trigger})."
    if event == "SessionEnd":
        reason = payload.get("reason", "")
        suffix = f" ({reason})" if reason else ""
        return f"{header} :checkered_flag: Session ended{suffix}."
    return f"{header} {event}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Send routine-task messages to Slack."
    )
    parser.add_argument(
        "--event",
        help="Claude Code hook event name. Reads payload JSON from stdin.",
    )
    parser.add_argument("--channel", help="Override destination channel.")
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress errors so hooks never block the session.",
    )
    parser.add_argument("message", nargs="*", help="Message text.")
    args = parser.parse_args(argv)

    if args.event:
        payload = read_hook_payload()
        text = format_event(args.event, payload)
    elif args.message:
        text = " ".join(args.message)
    else:
        text = sys.stdin.read().strip() if not sys.stdin.isatty() else ""

    if not text:
        if not args.quiet:
            print("slack_bot: nothing to send", file=sys.stderr)
        return 0 if args.quiet else 1

    ok, detail = send(text, channel=args.channel)
    if not ok and not args.quiet:
        print(f"slack_bot: {detail}", file=sys.stderr)
    return 0 if ok or args.quiet else 1


if __name__ == "__main__":
    sys.exit(main())
