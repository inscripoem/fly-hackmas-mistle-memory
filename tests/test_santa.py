"""Tests for Mistle-Memory core logic."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from santa import (  # noqa: E402
    GatewayError,
    MistleMemory,
    PineconeGateway,
    StateStore,
    classify,
    extract_person,
    extract_question_person,
)


class FakeGateway:
    def __init__(self, search_results=None, fail_upsert=False, fail_search=False):
        self.index = "mistle-memory"
        self.documents = []
        self.search_results = search_results or []
        self.fail_upsert = fail_upsert
        self.fail_search = fail_search
        self.search_calls = []

    def upsert_document(self, document):
        if self.fail_upsert:
            raise GatewayError("gateway HTTP 502: could not resolve the upstream target", 502)
        self.documents.append(document)
        return {"upserted_count": 1}

    def search_documents(self, query, top_k=5, filter_=None):
        self.search_calls.append({"query": query, "top_k": top_k, "filter": filter_})
        if self.fail_search:
            raise GatewayError("gateway HTTP 502: boom", 502)
        return self.search_results[:top_k]


class ClassificationTests(unittest.TestCase):
    def test_wish(self):
        self.assertEqual(classify("Ellie wants a Lego set"), "wish")

    def test_naughty(self):
        self.assertEqual(classify("I ate the last cookie"), "naughty")

    def test_nice(self):
        self.assertEqual(classify("I shared my lunch with a classmate"), "nice")

    def test_person_before_verb(self):
        self.assertEqual(extract_person("Ellie wants a Lego set"), "Ellie")

    def test_person_for_phrase(self):
        self.assertEqual(extract_person("a shiny bicycle for Ellie"), "Ellie")

    def test_person_default(self):
        self.assertEqual(extract_person("I ate the last cookie"), "you")

    def test_question_person(self):
        self.assertEqual(extract_question_person("What does Ellie want?"), "Ellie")
        self.assertIsNone(extract_question_person("what is happening"))


class MistleMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.store = StateStore(Path(self.tmpdir.name) / "state.json")

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_tell_stores_document_and_state(self):
        gateway = FakeGateway()
        agent = MistleMemory(gateway, self.store)
        result = agent.tell("Ellie wants a Lego set for Christmas.")
        self.assertTrue(result["ok"])
        self.assertTrue(result["stored"])
        self.assertEqual(result["record"]["kind"], "wish")
        self.assertEqual(result["record"]["person"], "Ellie")
        self.assertEqual(len(gateway.documents), 1)
        self.assertEqual(gateway.documents[0]["text"], "Ellie wants a Lego set for Christmas.")
        self.assertEqual(len(self.store.load()), 1)
        self.assertIn("Ellie", result["reply"])

    def test_tell_detects_conflicting_wish(self):
        gateway = FakeGateway(
            search_results=[
                {
                    "_id": "old",
                    "text": "Ellie wants a scooter",
                    "person": "Ellie",
                    "kind": "wish",
                    "created_at": "2026-12-28T00:00:00+00:00",
                }
            ]
        )
        agent = MistleMemory(gateway, self.store)
        result = agent.tell("Ellie wants a Lego set")
        self.assertIsNotNone(result["conflict"])
        self.assertEqual(result["conflict"]["text"], "Ellie wants a scooter")
        self.assertEqual(result["conflict"]["source"], "pinecone")
        self.assertIn("update", result["reply"])
        self.assertEqual(gateway.search_calls[0]["filter"], {"person": "Ellie"})

    def test_tell_degrades_when_upsert_fails(self):
        agent = MistleMemory(FakeGateway(fail_upsert=True), self.store)
        result = agent.tell("Sarah wants a teddy bear")
        self.assertFalse(result["ok"])
        self.assertFalse(result["stored"])
        self.assertEqual(self.store.load(), [])

    def test_ask_returns_matches(self):
        gateway = FakeGateway(
            search_results=[
                {
                    "_id": "mem-1",
                    "text": "Ellie wants a Lego set",
                    "person": "Ellie",
                    "kind": "wish",
                    "created_at": "2026-12-29T00:00:00+00:00",
                    "_score": 1.2,
                }
            ]
        )
        agent = MistleMemory(gateway, self.store)
        result = agent.ask("What does Ellie want?")
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["matches"]), 1)
        self.assertEqual(result["matches"][0]["source"], "pinecone")
        self.assertIn("Lego", result["reply"])

    def test_ask_without_matches(self):
        agent = MistleMemory(FakeGateway(), self.store)
        result = agent.ask("What does nobody want?")
        self.assertTrue(result["ok"])
        self.assertEqual(result["matches"], [])
        self.assertIn("nothing", result["reply"].lower())

    def test_ask_degrades_on_gateway_error(self):
        agent = MistleMemory(FakeGateway(fail_search=True), self.store)
        result = agent.ask("What does Ellie want?")
        self.assertFalse(result["ok"])
        self.assertEqual(result["matches"], [])

    def test_validation(self):
        agent = MistleMemory(FakeGateway(), self.store)
        with self.assertRaises(ValueError):
            agent.tell("   ")
        with self.assertRaises(ValueError):
            agent.ask("x" * 501)

    def test_state_persists_across_instances(self):
        agent = MistleMemory(FakeGateway(), self.store)
        agent.tell("Ellie wants a Lego set")
        second = MistleMemory(FakeGateway(), StateStore(Path(self.tmpdir.name) / "state.json"))
        entries = second.list_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["person"], "Ellie")

    def test_consecutive_wishes_trigger_local_conflict(self):
        agent = MistleMemory(FakeGateway(), self.store)
        first = agent.tell("Nora wants a bike for Christmas.")
        self.assertIsNone(first["conflict"])
        second = agent.tell("Nora wants a doll for Christmas.")
        self.assertIsNotNone(second["conflict"])
        self.assertEqual(second["conflict"]["text"], "Nora wants a bike for Christmas.")
        self.assertEqual(second["conflict"]["source"], "sprite-disk")
        self.assertIn("update", second["reply"])

    def test_resolve_replace_hides_old_wish_from_ask(self):
        gateway = FakeGateway(search_results=[])
        agent = MistleMemory(gateway, self.store)
        first = agent.tell("Nora wants a bike for Christmas.")
        second = agent.tell("Nora wants a doll for Christmas.")
        self.assertIsNotNone(second["conflict"])

        gateway.search_results = [
            {
                "_id": first["record"]["_id"],
                "text": first["record"]["text"],
                "person": "Nora",
                "kind": "wish",
                "created_at": first["record"]["created_at"],
            },
            {
                "_id": second["record"]["_id"],
                "text": second["record"]["text"],
                "person": "Nora",
                "kind": "wish",
                "created_at": second["record"]["created_at"],
            },
        ]
        resolved = agent.resolve(
            second["record"]["_id"], first["record"]["_id"], "replace"
        )
        self.assertTrue(resolved["ok"])
        self.assertEqual(resolved["superseded_id"], first["record"]["_id"])

        result = agent.ask("What does Nora want?")
        ids = [m["_id"] for m in result["matches"]]
        self.assertEqual(ids, [second["record"]["_id"]])
        self.assertNotIn("bike", result["reply"])

    def test_resolve_both_keeps_both_wishes(self):
        agent = MistleMemory(FakeGateway(search_results=[]), self.store)
        first = agent.tell("Nora wants a bike for Christmas.")
        second = agent.tell("Nora wants a doll for Christmas.")
        resolved = agent.resolve(
            second["record"]["_id"], first["record"]["_id"], "both"
        )
        self.assertTrue(resolved["ok"])
        result = agent.ask("What does Nora want?")
        texts = [m["text"] for m in result["matches"]]
        self.assertIn(first["record"]["text"], texts)
        self.assertIn(second["record"]["text"], texts)

    def test_resolve_replace_finds_reroute_candidate(self):
        gateway = FakeGateway(
            search_results=[
                {
                    "_id": "leo",
                    "text": "Leo wants a treehouse for Christmas.",
                    "person": "Leo",
                    "kind": "wish",
                    "created_at": "2026-12-24T12:00:00+00:00",
                    "_score": 2.5,
                },
                {
                    "_id": "milo",
                    "text": "Milo wants a robot dog for Christmas.",
                    "person": "Milo",
                    "kind": "wish",
                    "created_at": "2026-12-24T12:00:00+00:00",
                    "_score": 1.0,
                },
                {
                    "_id": "nina-new",
                    "text": "Nina wants a bicycle for Christmas.",
                    "person": "Nina",
                    "kind": "wish",
                    "created_at": "2026-12-29T00:00:00+00:00",
                    "_score": 1.5,
                },
            ]
        )
        agent = MistleMemory(gateway, self.store)
        result = agent.resolve(
            "nina-new",
            "nina-old",
            "replace",
            old_text="Nina wants a treehouse for Christmas.",
        )
        self.assertTrue(result["ok"])
        self.assertEqual(
            [candidate["person"] for candidate in result["reroute_candidates"]],
            ["Leo"],
        )
        self.assertEqual(
            result["reroute_candidates"][0]["text"],
            "Leo wants a treehouse for Christmas.",
        )

    def test_reroute_persists_across_instances(self):
        agent = MistleMemory(FakeGateway(), self.store)
        result = agent.reroute(
            "nina-old",
            "Nina wants a treehouse for Christmas.",
            "leo",
            "Leo wants a treehouse for Christmas.",
            "Leo",
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["reroute"]["from_person"], "Nina")
        self.assertEqual(result["reroute"]["to_person"], "Leo")
        second = MistleMemory(
            FakeGateway(), StateStore(Path(self.tmpdir.name) / "state.json")
        )
        reroutes = second.list_reroutes()
        self.assertEqual(len(reroutes), 1)
        self.assertEqual(reroutes[0]["to_person"], "Leo")

    def test_reroute_rejects_same_wish(self):
        agent = MistleMemory(FakeGateway(), self.store)
        with self.assertRaises(ValueError):
            agent.reroute(
                "same",
                "Nina wants a treehouse for Christmas.",
                "same",
                "Nina wants a treehouse for Christmas.",
            )

    def test_resolve_rejects_invalid_action(self):
        agent = MistleMemory(FakeGateway(), self.store)
        with self.assertRaises(ValueError):
            agent.resolve("new", "old", "delete")
        with self.assertRaises(ValueError):
            agent.resolve("", "old", "replace")

    def test_legacy_state_list_format_still_loads(self):
        state_path = Path(self.tmpdir.name) / "state.json"
        state_path.write_text('[{"_id": "old", "text": "hi"}]', encoding="utf-8")
        store = StateStore(state_path)
        self.assertEqual(store.load_state(), {
            "records": [{"_id": "old", "text": "hi"}],
            "superseded": [],
            "reroutes": [],
        })

    def test_ask_filters_by_named_person(self):
        gateway = FakeGateway(
            search_results=[
                {"_id": "a", "text": "Milo wants a robot dog", "person": "Milo", "kind": "wish"},
                {"_id": "b", "text": "Ellie wants a bike", "person": "Ellie", "kind": "wish"},
            ]
        )
        agent = MistleMemory(gateway, self.store)
        result = agent.ask("What does Milo want?")
        self.assertEqual([m["_id"] for m in result["matches"]], ["a"])
        self.assertNotIn("Ellie", result["reply"])

    def test_ask_merges_local_records_when_index_lags(self):
        gateway = FakeGateway(search_results=[])
        agent = MistleMemory(gateway, self.store)
        agent.tell("Milo wants a robot dog for Christmas.")
        result = agent.ask("What does Milo want?")
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["matches"]), 1)
        self.assertEqual(result["matches"][0]["person"], "Milo")
        self.assertEqual(result["matches"][0]["source"], "sprite-disk")

    def test_corrupt_state_file_is_not_overwritten(self):
        state_path = Path(self.tmpdir.name) / "state.json"
        state_path.write_text("{not json", encoding="utf-8")
        agent = MistleMemory(FakeGateway(), StateStore(state_path))
        result = agent.tell("Sam wants a kite")
        self.assertTrue(result["ok"])
        self.assertFalse(result["state_saved"])
        self.assertEqual(state_path.read_text(encoding="utf-8"), "{not json")
        self.assertEqual(agent.list_entries(), [])

    def test_gateway_validates_responses(self):
        class StubGateway(PineconeGateway):
            def __init__(self, response):
                super().__init__("http://example.invalid", "idx")
                self.response = response

            def _call(self, *args, **kwargs):
                return self.response

        with self.assertRaises(GatewayError):
            StubGateway({}).upsert_document({"text": "x"})
        with self.assertRaises(GatewayError):
            StubGateway({"matches": "nope"}).search_documents("q")


if __name__ == "__main__":
    unittest.main()
