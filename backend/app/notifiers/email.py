import re
import smtplib
from email.message import EmailMessage
from email.utils import formatdate
from html import escape

from ..config import settings
from .errors import NotifierError

_URL = re.compile(r"https?://\S+")
_TEXTS = {
    "en": ("Open in Candlr", "Sent by your Candlr calendar."),
    "fr": ("Ouvrir dans Candlr", "Envoyé par votre calendrier Candlr."),
}
_FONT = "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def _linkify(line: str) -> str:
    parts, end = [], 0
    for match in _URL.finditer(line):
        url = escape(match.group())
        parts += [escape(line[end:match.start()]), f'<a href="{url}" style="color:#c5545c;word-break:break-all">{url}</a>']
        end = match.end()
    return "".join([*parts, escape(line[end:])])


def render_html(title: str, body: str, language: str = "en", button: str | None = None) -> str:
    """The HTML version of a message. A line that holds only a link to
    this app becomes a button. Tables and inline styles, because mail apps ignore most CSS, and
    no remote image, because they block those."""
    language = "fr" if language == "fr" else "en"
    open_label, footer = _TEXTS[language]
    blocks = []
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        if _URL.fullmatch(line) and line.startswith(settings.server_url.rstrip("/") + "/"):
            blocks.append(
                '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px 0 8px"><tr>'
                '<td bgcolor="#c5545c" style="border-radius:8px">'
                f'<a href="{escape(line)}" style="display:inline-block;padding:12px 22px;{_FONT};font-size:15px;'
                f'font-weight:600;color:#ffffff;text-decoration:none">{escape(button or open_label)}</a>'
                "</td></tr></table>"
            )
        else:
            blocks.append(f'<p style="margin:0 0 12px;{_FONT};font-size:16px;line-height:1.5;color:#3f3f46">{_linkify(line)}</p>')
    return (
        f'<!DOCTYPE html><html lang="{language}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{escape(title)}</title></head><body style="margin:0;padding:0;background:#f5f5f4">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#f5f5f4"><tr>'
        '<td align="center" style="padding:32px 16px">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px">'
        f'<tr><td style="padding:0 4px 16px;{_FONT};font-size:15px;font-weight:700;color:#c5545c">Candlr</td></tr>'
        '<tr><td bgcolor="#ffffff" style="padding:28px;border:1px solid #e7e5e4;border-radius:14px">'
        f'<h1 style="margin:0 0 14px;{_FONT};font-size:21px;line-height:1.3;color:#18181b">{escape(title)}</h1>'
        f'{"".join(blocks)}</td></tr>'
        f'<tr><td style="padding:16px 4px 0;{_FONT};font-size:12px;color:#71717a">{escape(footer)}</td></tr>'
        "</table></td></tr></table></body></html>"
    )


def build(to_email: str, title: str, body: str, language: str = "en", button: str | None = None) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = " ".join(title.split())
    msg["From"] = settings.from_email or settings.smtp_username or "candlr@localhost"
    msg["To"] = to_email
    msg["Date"] = formatdate()
    msg.set_content(body, cte="quoted-printable")
    msg.add_alternative(render_html(title, body, language, button), subtype="html", cte="quoted-printable")
    return msg


def send(to_email: str, title: str, body: str, config: dict, language: str = "en", button: str | None = None) -> None:
    if not settings.smtp_address:
        raise NotifierError("SMTP is not configured on this instance")

    try:
        msg = build(to_email, title, body, language, button)
        if settings.smtp_encryption == "ssl":
            server = smtplib.SMTP_SSL(settings.smtp_address, settings.smtp_port, timeout=10)
        else:
            server = smtplib.SMTP(settings.smtp_address, settings.smtp_port, timeout=10)
        with server:
            if settings.smtp_encryption == "tls":
                server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.sendmail(msg["From"], [to_email], msg.as_bytes())
    except Exception as e:
        raise NotifierError(f"SMTP error: {e}") from e
