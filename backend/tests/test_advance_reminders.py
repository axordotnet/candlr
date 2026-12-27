import os
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("SECRET_KEY", "advance-tests-only-not-a-real-secret-key")
os.environ.setdefault("DATABASE_URL", "sqlite://")

from alembic import command
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.data_transfer import export_csv, export_json, load_user_people, parse_csv, parse_json
from app.database import Base
from app.models import Event, EventType, NotificationChannel, Person, ReminderDelivery, User
from app.notifiers import ntfy
from app.reminders import message, run_once
from app.schemas import EventInput


class AdvanceReminderTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(bind=self.engine)
        patcher = patch.object(settings, "timezone", "Europe/Paris")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.engine.dispose)
        # The birthday is Sep 30; 14 days ahead is Sep 16.
        self.now = datetime(2026, 9, 16, 7, tzinfo=timezone.utc)
        self.sender = Mock()
        with self.sessions() as db:
            db.add(User(id=1, username="test", email="t@example.com", notify_time="09:00", language="fr"))
            db.add(EventType(id=1, user_id=1, name="Birthday"))
            db.add(Person(id=1, user_id=1, name="Alex"))
            db.add(Event(id=1, person_id=1, event_type_id=1, month=9, day=30, year=1996, advance_days=14))
            db.add(NotificationChannel(id=1, user_id=1, channel="email", enabled=True))
            db.commit()

    def scan(self, **delta):
        self.sender.reset_mock()
        run_once(self.sessions, self.now + timedelta(**delta), self.sender)
        return [call.args[4:6] for call in self.sender.call_args_list]

    def edit(self, **values):
        with self.sessions() as db:
            for name, value in values.items():
                setattr(db.get(Event, 1), name, value)
            db.commit()

    def test_sent_once_ahead_then_once_on_the_day(self):
        self.assertEqual(self.scan(days=-1), [])
        self.assertEqual(self.scan(minutes=-1), [])  # before the account's notify time
        [(title, body)] = self.scan()
        self.assertEqual(title, "À préparer : Anniversaire")
        self.assertIn("Alex fête ses 30 ans dans 14 jours (30 septembre).", body)
        self.assertIn("cadeau", body)
        for day in range(0, 14):
            self.assertEqual(self.scan(days=day, hours=1), [])
        [(title, body)] = self.scan(days=14)
        self.assertEqual(title, "Rappel : Anniversaire")
        self.assertIn("Alex fête ses 30 ans aujourd'hui.", body)
        self.assertEqual(self.scan(days=14, hours=2), [])
        self.assertEqual(self.scan(days=15), [])

    def test_off_by_default(self):
        self.edit(advance_days=None)
        self.assertEqual(self.scan(), [])
        self.assertEqual(len(self.scan(days=14)), 1)

    def test_works_without_the_same_day_reminder(self):
        self.edit(notify=False)
        self.assertEqual(len(self.scan()), 1)
        self.assertEqual(self.scan(days=14), [])

    def test_catches_up_after_downtime(self):
        [(_, body)] = self.scan(days=5)
        self.assertIn("dans 9 jours", body)
        self.assertEqual(self.scan(days=6), [])

    def test_eve_and_next_year(self):
        [(_, body)] = self.scan(days=13)
        self.assertIn("demain (30 septembre)", body)
        self.assertEqual(len(self.scan(days=365)), 1)

    def test_crosses_new_year(self):
        self.edit(month=1, day=5)
        self.now = datetime(2026, 12, 22, 9, tzinfo=timezone.utc)
        [(_, body)] = self.scan()
        self.assertIn("ses 31 ans dans 14 jours (5 janvier)", body)

    def test_failed_advance_reminder_is_retried(self):
        self.sender.side_effect = RuntimeError("down")
        run_once(self.sessions, self.now, self.sender)
        self.sender.side_effect = None
        self.assertEqual(self.scan(minutes=4), [])
        self.assertEqual(len(self.scan(minutes=5)), 1)
        with self.sessions() as db:
            [row] = db.query(ReminderDelivery).all()
            self.assertEqual((row.kind, row.occurrence_date), ("advance", date(2026, 9, 30)))
            self.assertIsNotNone(row.sent_at)

    def test_texts(self):
        with self.sessions() as db:
            event = db.get(Event, 1)
            today, on = date(2026, 9, 16), date(2026, 9, 30)
            self.assertEqual(message(event, today, on, "en"), (
                "Birthday coming up", "Alex turns 30 in 14 days (September 30). Time to plan a gift."))
            # No wording for German yet: English, as before.
            self.assertEqual(message(event, on, language="de")[1], "Alex turns 30 today.")
            event.year, event.year_known = None, False
            self.assertEqual(message(event, on, language="fr")[1], "Alex : Anniversaire, aujourd'hui.")
            event.event_type.name = "Fête"
            event.year, event.year_known = 2025, True
            self.assertEqual(message(event, on, language="fr"), ("Rappel : Fête", "Alex : Fête, aujourd'hui, 1 an."))

    def test_bounds(self):
        for value in (0, -1, 181):
            with self.assertRaises(ValidationError):
                EventInput(event_type_id=1, month=1, day=1, advance_days=value)
        self.assertIsNone(EventInput(event_type_id=1, month=1, day=1).advance_days)

    def test_export_and_import_keep_it(self):
        with self.sessions() as db:
            people = load_user_people(db, 1)
            for parsed in (parse_json(export_json(people, [])), parse_csv(export_csv(people).lstrip("\ufeff"))):
                self.assertEqual(parsed.errors, [])
                self.assertEqual(parsed.people["alex"][1][0].advance_days, 14)
        # Files exported by the original Candlr have no such column.
        self.assertIsNone(parse_csv("name,month,day\nAlex,9,30\n").people["alex"][1][0].advance_days)
        self.assertEqual(parse_csv("name,month,day,advance_days\nAlex,9,30,abc\n").skipped, 1)

    def test_ntfy_accepts_accents_in_title(self):
        with patch("app.notifiers.ntfy.netguard.request") as request:
            ntfy.send("À préparer", "x", {"topic": "t"})
        self.assertEqual(request.call_args.kwargs["headers"]["Title"], "À préparer".encode())


class MigrationTests(unittest.TestCase):
    def test_existing_candlr_database_upgrades_and_keeps_its_data(self):
        with tempfile.TemporaryDirectory() as folder:
            url = f"sqlite:///{folder}/candlr.db"
            config = Config()  # no ini file: leaves the test run's logging alone
            config.set_main_option("script_location", str(Path(__file__).parents[1] / "alembic"))
            with patch.object(settings, "database_url", url):
                command.upgrade(config, "013")
                engine = create_engine(url)
                with engine.begin() as db:
                    db.execute(text("INSERT INTO users (id, username, email) VALUES (1, 'a', 'a@example.com')"))
                    db.execute(text("INSERT INTO event_types (id, user_id, name, is_default, sort_order) VALUES (1, 1, 'Birthday', 1, 0)"))
                    db.execute(text("INSERT INTO people (id, user_id, name) VALUES (1, 1, 'Alex')"))
                    db.execute(text("INSERT INTO events (id, person_id, event_type_id, month, day, year_known, notify) VALUES (1, 1, 1, 9, 30, 0, 1)"))
                    db.execute(text("INSERT INTO reminder_deliveries (event_id, occurrence_date, channel, attempts) VALUES (1, '2026-09-30', 'email', 1)"))
                command.upgrade(config, "heads")
                insert = "INSERT INTO reminder_deliveries (event_id, occurrence_date, channel, attempts, kind) VALUES (1, '2026-09-30', 'email', 1, 'advance')"
                with engine.begin() as db:
                    self.assertEqual(db.execute(text("SELECT advance_days FROM events")).all(), [(None,)])
                    self.assertEqual(db.execute(text("SELECT kind FROM reminder_deliveries")).all(), [("day",)])
                    db.execute(text(insert))
                with self.assertRaises(Exception), engine.begin() as db:
                    db.execute(text(insert))
                command.downgrade(config, "013")
                with engine.begin() as db:
                    self.assertEqual(db.execute(text("SELECT count(*) FROM reminder_deliveries")).scalar(), 1)
                engine.dispose()


if __name__ == "__main__":
    unittest.main()
