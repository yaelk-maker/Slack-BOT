# Slack-BOT

A small Slack bot that Claude Code uses to post notifications for routine
session tasks (session start, task completion, subagent finish, input
requested, session end).

## How it works

`slack_bot.py` is a zero-dependency Python script (stdlib only) that posts to
Slack via either:

- `SLACK_BOT_TOKEN` + `SLACK_CHANNEL` → `chat.postMessage`, or
- `SLACK_WEBHOOK_URL` → incoming webhook.

`.claude/settings.json` registers the script as hook commands for the
`SessionStart`, `Stop`, `SubagentStop`, `Notification`, and `SessionEnd`
events, so every routine task gets a Slack message automatically.

## Setup

1. Create a Slack app and either grant it `chat:write` (bot token) or enable
   incoming webhooks.
2. Export the credentials before launching Claude Code:

   ```bash
   cp .env.example .env          # then fill in the values
   set -a && . ./.env && set +a  # or any mechanism that exports them
   ```

3. Run Claude Code from this repo. The hooks in `.claude/settings.json` will
   invoke `slack_bot.py` with `--quiet` so Slack failures never block your
   session.

## Manual use

```bash
python3 slack_bot.py "Deploy finished"
python3 slack_bot.py --channel "#ops" "Nightly job done"
echo "custom text" | python3 slack_bot.py
```

## Event payloads

When called with `--event <name>`, the script reads the hook JSON payload
from stdin (as Claude Code provides it) and formats a short message including
the project directory name and session id prefix.
