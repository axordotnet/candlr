import os
import re
import unittest
from email import message_from_bytes, policy
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SECRET_KEY", "french-tests-only-not-a-real-secret-key")
os.environ.setdefault("DATABASE_URL", "sqlite://")

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import i18n
from app.config import settings
from app.database import Base, get_db
from app.models import NotificationChannel
from app.notifiers import email as email_notifier
from app.reminder_text import calendar_title
from app.routers import auth, notifications

ACCOUNT = {"username": "alice", "email": "a@example.com", "password": "pw-12345678"}


class FrenchTextTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine)
        app = FastAPI()
        app.state.limiter = auth.limiter
        auth.limiter.reset()
        i18n.install(app)
        app.include_router(auth.router)
        app.include_router(notifications.router)

        def get_test_db():
            with self.sessions() as db:
                yield db

        app.dependency_overrides[get_db] = get_test_db
        self.client = TestClient(app, base_url="https://testserver")

    def french(self):
        self.client.cookies.set(i18n.LANGUAGE_COOKIE, "fr")

    def test_errors_follow_the_browser_language(self):
        self.assertEqual(self.client.get("/auth/me").json()["detail"], "Not authenticated")
        self.french()
        res = self.client.get("/auth/me")
        self.assertEqual((res.status_code, res.json()["detail"]), (401, "Vous n'êtes pas connecté"))

    def test_validation_errors_keep_their_shape(self):
        self.french()
        res = self.client.post("/auth/register", json={**ACCOUNT, "password": "x"})
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["detail"][0]["loc"], ["body", "password"])
        self.assertEqual(res.json()["detail"][0]["msg"], "Au moins 8 caractère(s)")

    def test_new_account_keeps_the_language_of_the_sign_up_page(self):
        self.french()
        self.assertEqual(self.client.post("/auth/register", json=ACCOUNT).json()["language"], "fr")

    def test_unknown_language_cookie_is_ignored(self):
        self.client.cookies.set(i18n.LANGUAGE_COOKIE, "xx")
        self.assertEqual(self.client.post("/auth/register", json=ACCOUNT).json()["language"], "en")

    def test_test_notification_uses_the_account_language(self):
        self.french()
        user_id = self.client.post("/auth/register", json=ACCOUNT).json()["id"]
        with self.sessions() as db:
            db.add(NotificationChannel(user_id=user_id, channel="email", enabled=True, config={}))
            db.commit()
        with patch.object(notifications.dispatch, "send") as send:
            self.assertEqual(self.client.post("/notifications/channels/email/test").status_code, 200)
        self.assertEqual(send.call_args.args[4], "Notification de test Candlr")

    def test_every_fixed_api_error_has_a_french_text(self):
        source = "".join(p.read_text() for p in Path(i18n.__file__).parent.rglob("*.py") if p.name != "i18n.py")
        details = set(re.findall(r'HTTPException\([^"]{0,80}detail="([^"]+)"', source))
        self.assertGreater(len(details), 30)
        # A programming error of the client, never shown in the interface.
        details.discard("ids must match your full set of event types")
        self.assertEqual([d for d in sorted(details) if i18n.translate(d, "fr") == d], [])

    def test_calendar_feed_titles(self):
        self.assertEqual(calendar_title("Alex", "Birthday", "fr"), "Anniversaire : Alex")
        self.assertEqual(calendar_title("Alex", "Birthday"), "Alex's Birthday")


class EmailTests(unittest.TestCase):
    def test_text_and_html_versions(self):
        link = "https://candlr.example/events?open=1&x=2"
        body = f"Zoé <b> fête ses 30 ans.\n- Livre https://shop.example/x?a=1&b=2\n{link}"
        with patch.object(settings, "server_url", "https://candlr.example"):
            raw = email_notifier.build("a@example.com", "À préparer : Anniversaire", body, "fr").as_bytes()
        raw.decode("ascii")  # safe for any mail server
        msg = message_from_bytes(raw, policy=policy.default)
        self.assertEqual(msg["Subject"], "À préparer : Anniversaire")
        self.assertIn(link, msg.get_body(("plain",)).get_content())
        html = msg.get_body(("html",)).get_content()
        self.assertIn("Zoé &lt;b&gt; fête ses 30 ans.", html)
        self.assertIn('href="https://candlr.example/events?open=1&amp;x=2"', html)
        self.assertEqual(html.count("Ouvrir dans Candlr"), 1)
        self.assertIn('<a href="https://shop.example/x?a=1&amp;b=2" style="color', html)

    def test_sent_through_smtp(self):
        with patch.object(settings, "smtp_address", "mail.example"), patch.object(settings, "smtp_encryption", "none"), \
                patch.object(email_notifier.smtplib, "SMTP") as smtp:
            email_notifier.send("a@example.com", "Rappel", "Bonjour é", {}, "fr")
        sender, recipients, raw = smtp.return_value.sendmail.call_args.args
        self.assertEqual(recipients, ["a@example.com"])
        self.assertIn(b"multipart/alternative", raw)


if __name__ == "__main__":
    unittest.main()
