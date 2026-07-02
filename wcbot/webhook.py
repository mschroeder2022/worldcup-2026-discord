"""Discord incoming-webhook poster (post-only; no bot token, no gateway)."""

from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger(__name__)


class DiscordPoster:
    def __init__(self, webhook_url: str, dry_run: bool = False, timeout: float = 10.0):
        self.webhook_url = webhook_url
        self.dry_run = dry_run
        self.timeout = timeout
        self.session = requests.Session()

    def post(
        self,
        embeds: list[dict] | None = None,
        content: str | None = None,
        mention_role_id: str | None = None,
    ) -> bool:
        """Send one webhook message. Returns True on success."""
        if self.dry_run:
            print(render_message_console(content, embeds))
            return True

        payload: dict = {"allowed_mentions": {"parse": []}}
        if content:
            payload["content"] = content
        if embeds:
            payload["embeds"] = embeds
        if mention_role_id:
            payload["allowed_mentions"] = {"roles": [mention_role_id]}

        delay = 2.0
        for attempt in range(4):
            try:
                resp = self.session.post(
                    self.webhook_url,
                    json=payload,
                    params={"wait": "true"},
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                log.warning("Webhook post failed (%s), attempt %d", exc, attempt + 1)
                time.sleep(delay)
                delay *= 2
                continue
            if resp.status_code == 429:
                try:
                    retry_after = float(resp.json().get("retry_after", delay))
                except (ValueError, requests.RequestException):
                    retry_after = delay
                log.warning("Discord rate limited; retrying in %.1fs", retry_after)
                time.sleep(min(retry_after, 30.0))
                continue
            if resp.status_code >= 500:
                time.sleep(delay)
                delay *= 2
                continue
            if resp.ok:
                titles = "; ".join(e.get("title", "") for e in embeds or [])
                log.info("Posted to Discord: %s", titles or (content or "")[:80])
                return True
            log.error("Webhook rejected (%d): %s", resp.status_code, resp.text[:300])
            return False
        log.error("Webhook post gave up after retries")
        return False


def render_message_console(content: str | None, embeds: list[dict] | None) -> str:
    """Human-readable dump of a webhook payload for --dry-run."""
    width = 64
    lines = ["┌" + "─" * width]
    if content:
        lines.append("│ content: " + content)
    for embed in embeds or []:
        if embed.get("title"):
            lines.append("│ ▌ " + embed["title"])
        for raw in (embed.get("description") or "").splitlines():
            lines.append("│   " + raw)
        for f in embed.get("fields") or []:
            lines.append("│   ◦ " + f.get("name", ""))
            for raw in (f.get("value") or "").splitlines():
                lines.append("│     " + raw)
        footer = (embed.get("footer") or {}).get("text")
        if footer:
            lines.append("│   — " + footer)
        lines.append("├" + "─" * width)
    lines[-1] = "└" + "─" * width
    return "\n".join(lines)
