from sqlalchemy.orm import Session

from ..models import User
from . import email as email_notifier
from . import ntfy as ntfy_notifier
from . import discord as discord_notifier
from . import telegram as telegram_notifier
from . import pushover as pushover_notifier
from . import gotify as gotify_notifier
from . import webpush as webpush_notifier
from .errors import NotifierError

_SENDERS = {
    "email": lambda db, user, title, body, config: email_notifier.send(user.email, title, body, config, user.language),
    "ntfy": lambda db, user, title, body, config: ntfy_notifier.send(title, body, config),
    "discord": lambda db, user, title, body, config: discord_notifier.send(title, body, config),
    "telegram": lambda db, user, title, body, config: telegram_notifier.send(title, body, config),
    "pushover": lambda db, user, title, body, config: pushover_notifier.send(title, body, config),
    "gotify": lambda db, user, title, body, config: gotify_notifier.send(title, body, config),
}


# Longest body each service accepts, with some room for the title. The unit is
# characters, or UTF-8 bytes where the service counts those.
_LIMITS = {
    "discord": (1800, False),
    "telegram": (3900, False),
    "pushover": (1000, False),
    "ntfy": (4000, True),
    "webpush": (2500, True),
}


def fit(body: str, channel: str) -> str:
    """Shortens a body that the service would reject, keeping its last line:
    that is the link to the card."""
    if channel not in _LIMITS:
        return body
    limit, in_bytes = _LIMITS[channel]

    def size(text):
        return len(text.encode("utf-8")) if in_bytes else len(text)

    if size(body) <= limit:
        return body
    text, _, last = body.rpartition("\n")
    if not last.startswith(("http://", "https://")):
        text, last = body, ""
    ending = "…" + (f"\n{last}" if last else "")
    room = max(0, limit - size(ending))
    text = text.encode("utf-8")[:room].decode("utf-8", "ignore") if in_bytes else text[:room]
    return text.rstrip() + ending


def send(db: Session, user: User, channel: str, config: dict, title: str, body: str, *, url: str | None = None) -> None:
    """Sends one message on one channel. Raises NotifierError on failure.

    Used both by the settings page's "send test" button, and by the
    reminder worker.
    """
    body = fit(body, channel)
    if channel == "webpush":
        webpush_notifier.send(db, user.id, title, body, url=url)
        return
    sender = _SENDERS.get(channel)
    if not sender:
        raise NotifierError(f"Unknown channel: {channel}")
    sender(db, user, title, body, config or {})
