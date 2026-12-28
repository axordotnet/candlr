import json
import os
import unittest
from datetime import date
from unittest.mock import patch

os.environ.setdefault("SECRET_KEY", "preparation-tests-only-not-a-real-secret-key")
os.environ.setdefault("DATABASE_URL", "sqlite://")

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import events_logic
from app.database import Base, get_db
from app.dependencies import get_current_user
from app.models import Event, Gift, User
from app.notifiers.dispatch import fit
from app.reminder_text import reminder_text
from app.routers import card_shares, data, people, preparation
from app.seed import seed_default_event_types

TODAY = date(2026, 12, 28)
BIRTHDAY = date(2027, 1, 6)


class PreparationTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine)
        with self.sessions() as db:
            for name in ("alice", "bob"):
                user = User(username=name, email=f"{name}@example.com", hashed_password="x")
                db.add(user)
                db.commit()
                seed_default_event_types(db, user.id)
        self.user_id = 1
        self.set_today(TODAY)
        app = FastAPI()
        for module in (people, preparation, data):
            app.include_router(module.router)

        def get_test_db():
            with self.sessions() as db:
                yield db

        def user():
            with self.sessions() as db:
                return db.get(User, self.user_id)

        app.dependency_overrides[get_db] = get_test_db
        app.dependency_overrides[get_current_user] = user
        self.client = TestClient(app)
        card = {"name": "Zoé", "event": {"event_type_id": 1, "month": 1, "day": 6, "year": 1997, "advance_days": 14}}
        self.card = self.client.post("/people", json=card).json()

    def set_today(self, day):
        for module in (events_logic, preparation):
            patcher = patch.object(module, "_today", lambda: day)
            patcher.start()
            self.addCleanup(patcher.stop)

    def gift(self, **values):
        res = self.client.post("/people/1/gifts", json=values)
        self.assertEqual(res.status_code, 201, res.text)
        return res.json()["gifts"][-1]

    def text(self, today, occurrence=BIRTHDAY, language="fr"):
        with self.sessions() as db:
            return reminder_text(db.get(Event, 1), occurrence, today, language)[1]

    def test_gift_life_cycle(self):
        gift = self.gift(idea="  Un   livre ", price_cents=2490, link="https://shop.example/x?a=1&b=2")
        self.assertEqual((gift["idea"], gift["status"], gift["given_year"]), ("Un livre", "idea", None))
        gift = self.client.put("/gifts/1", json={"idea": "Un livre", "status": "given"}).json()["gifts"][0]
        self.assertEqual((gift["status"], gift["given_year"], gift["price_cents"]), ("given", 2026, None))
        self.assertEqual(self.client.delete("/gifts/1").json()["gifts"], [])

    def test_invalid_gifts_are_refused(self):
        for bad in ({"idea": " "}, {"idea": "x", "link": "javascript:alert(1)"}, {"idea": "x", "link": 'https://a"b'},
                    {"idea": "x", "price_cents": -1}, {"idea": "x", "status": "lost"}):
            self.assertEqual(self.client.post("/people/1/gifts", json=bad).status_code, 422, bad)

    def test_another_user_reaches_nothing(self):
        self.gift(idea="Livre")
        self.user_id = 2
        self.assertEqual(self.client.post("/people/1/gifts", json={"idea": "x"}).status_code, 404)
        self.assertEqual(self.client.put("/gifts/1", json={"idea": "x"}).status_code, 404)
        self.assertEqual(self.client.delete("/gifts/1").status_code, 404)
        self.assertEqual(self.client.put("/events/1/message", json={"message": "x"}).status_code, 404)

    def test_editing_the_card_keeps_gifts_and_message(self):
        self.gift(idea="Livre")
        self.client.put("/events/1/message", json={"message": "Bon anniversaire"})
        event = {"id": 1, "event_type_id": 1, "month": 1, "day": 7, "year": 1997}
        saved = self.client.put("/cards/1", json={"name": "Zoé B", "events": [event]}).json()
        self.assertEqual(len(saved["gifts"]), 1)
        self.assertTrue(saved["events"][0]["message_ready"])

    def test_deleting_the_card_deletes_its_gifts(self):
        self.gift(idea="Livre")
        self.client.delete("/people/1")
        with self.sessions() as db:
            self.assertEqual(db.query(Gift).count(), 0)

    def test_advance_reminder_lists_ideas_then_the_gift_that_is_ready(self):
        self.assertEqual(self.text(TODAY), "Zoé fête ses 30 ans dans 9 jours (6 janvier). C'est le moment de penser au cadeau.")
        self.gift(idea="Livre", price_cents=2490, link="https://shop.example/x")
        self.gift(idea="Écharpe", price_cents=3000)
        self.assertEqual(self.text(TODAY).split("\n")[1:],
                         ["", "Idées cadeaux :", "- Livre (24,90 €) https://shop.example/x", "- Écharpe (30 €)"])
        self.client.put("/gifts/2", json={"idea": "Écharpe", "status": "bought"})
        self.assertEqual(self.text(TODAY), "Zoé fête ses 30 ans dans 9 jours (6 janvier). Cadeau prêt : Écharpe.")
        self.assertIn("Gift ready: Écharpe.", self.text(TODAY, language="en"))

    def test_only_the_day_reminder_carries_the_message(self):
        self.client.put("/events/1/message", json={"message": "Bon anniversaire !\nBises"})
        self.assertNotIn("Bises", self.text(TODAY))
        self.assertEqual(self.text(BIRTHDAY),
                         "Zoé fête ses 30 ans aujourd'hui.\n\nVotre message préparé :\nBon anniversaire !\nBises")

    def test_nothing_prepared_for_one_year_comes_back_the_next(self):
        self.client.put("/events/1/message", json={"message": "Bon anniversaire"})
        self.gift(idea="Écharpe", status="bought")
        self.assertIn("Cadeau à offrir : Écharpe.", self.text(BIRTHDAY))
        self.assertEqual(self.text(date(2028, 1, 6), date(2028, 1, 6)), "Zoé fête ses 31 ans aujourd'hui.")
        self.assertIn("penser au cadeau", self.text(date(2027, 12, 28), date(2028, 1, 6)))
        self.set_today(date(2027, 1, 7))
        self.assertFalse(self.client.get("/people/1").json()["events"][0]["message_ready"])

    def test_blank_message_clears_it(self):
        self.client.put("/events/1/message", json={"message": "x"})
        event = self.client.put("/events/1/message", json={"message": "  "}).json()["events"][0]
        self.assertEqual((event["message"], event["message_date"]), (None, None))

    def test_json_export_and_import_keep_the_preparation(self):
        self.gift(idea="Livre", price_cents=2490, link="https://shop.example/x")
        self.gift(idea="Vélo", status="given", given_year=2024)
        self.client.put("/events/1/message", json={"message": "Bon anniversaire"})
        exported = self.client.get("/data/export?format=json")
        self.assertEqual(exported.status_code, 200, exported.text)
        upload = {"file": ("a.json", exported.content)}
        self.user_id = 2
        self.assertEqual(self.client.post("/data/import", files=upload).json()["errors"], [])
        self.client.post("/data/import", files=upload)  # importing twice adds nothing
        card = self.client.get("/people").json()[0]
        self.assertEqual([(g["idea"], g["status"], g["given_year"], g["price_cents"]) for g in card["gifts"]],
                         [("Livre", "idea", None, 2490), ("Vélo", "given", 2024, None)])
        self.assertTrue(card["events"][0]["message_ready"])
        bad = {"people": [{"name": "X", "events": [{"month": 1, "day": 1}], "gifts": [{"idea": "a", "link": "javascript:x"}, 3]}]}
        res = self.client.post("/data/import", files={"file": ("a.json", json.dumps(bad))}).json()
        self.assertEqual((res["events_added"], res["invalid_rows"]), (1, 2))

    def test_groups_reuse_the_spelling_in_use(self):
        self.client.post("/people", json={"name": "Bob", "event": {"event_type_id": 1, "month": 2, "day": 3, "year_known": False}})
        self.assertEqual(self.client.put("/people/1/group", json={"group_name": "  Équipe  A "}).json()["group_name"], "Équipe A")
        bulk = {"action": "set_group", "ids": [2, 99], "group_name": "équipe a"}
        self.assertEqual(self.client.post("/people/bulk", json=bulk).json(), {"people": 1, "dates": 0})
        self.assertEqual({p["group_name"] for p in self.client.get("/people").json()}, {"Équipe A"})
        self.assertEqual(self.client.get("/groups").json(), ["Équipe A"])
        self.client.post("/people/bulk", json={**bulk, "ids": [1, 2], "group_name": " "})
        self.assertEqual(self.client.get("/groups").json(), [])

    def test_groups_are_private_to_their_owner(self):
        self.client.put("/people/1/group", json={"group_name": "Famille"})
        self.user_id = 2
        self.assertEqual(self.client.get("/groups").json(), [])
        self.assertEqual(self.client.put("/people/1/group", json={"group_name": "x"}).status_code, 404)
        self.client.post("/people/bulk", json={"action": "set_group", "ids": [1], "group_name": "x"})
        self.user_id = 1
        self.assertEqual(self.client.get("/people/1").json()["group_name"], "Famille")

    def test_groups_survive_card_edits_and_both_export_formats(self):
        self.client.put("/people/1/group", json={"group_name": "Famille"})
        event = {"id": 1, "event_type_id": 1, "month": 1, "day": 6, "year": 1997}
        self.assertEqual(self.client.put("/cards/1", json={"name": "Zoé", "events": [event]}).json()["group_name"], "Famille")
        files = {kind: self.client.get(f"/data/export?format={kind}").content for kind in ("json", "csv")}
        self.user_id = 2
        for kind, content in files.items():
            self.client.post("/data/import", files={"file": (f"a.{kind}", content)})
            card = self.client.get("/people").json()[0]
            self.assertEqual(card["group_name"], "Famille", kind)
            self.client.delete(f"/people/{card['id']}")

    def test_card_shares_do_not_carry_the_preparation(self):
        fields = set(card_shares.CardShareOut.model_json_schema()["$defs"]["CardShareEventOut"]["properties"])
        self.assertFalse(fields & {"message", "gifts"})


class FitTests(unittest.TestCase):
    def test_long_bodies_keep_their_link(self):
        body = "é" * 5000 + "\nhttps://candlr.example/events?open=1"
        for channel, size in (("discord", 1800), ("pushover", 1000), ("telegram", 3900)):
            short = fit(body, channel)
            self.assertLessEqual(len(short), size)
            self.assertTrue(short.endswith("…\nhttps://candlr.example/events?open=1"))
        self.assertLessEqual(len(fit(body, "ntfy").encode()), 4000)
        self.assertEqual(fit(body, "email"), body)
        self.assertEqual(fit("court", "discord"), "court")


if __name__ == "__main__":
    unittest.main()
