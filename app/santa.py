"""Core logic for Mistle-Memory: Santa's Naughty-or-Nice Memory Machine."""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

API_VERSION = "2026-10"
DEFAULT_GATEWAY = "http://sprite.internal/v1/gateway/pinecone/l2g0gAP5AE2X9jYC56pCHw"
DEFAULT_INDEX = "mistle-memory"
NAMESPACE = "__default__"
INCLUDE_FIELDS = ["text", "person", "kind", "created_at"]
MAX_TEXT_LENGTH = 500
MAX_MEMORIES = 20

_WISH_RE = re.compile(
    r"\b(want|wants|wanted|wish|wishes|wishlist|hope|hopes|would like|"
    r"asked for|asks for|asking for|gift|present)\b",
    re.IGNORECASE,
)
_NAUGHTY_RE = re.compile(
    r"\b(ate|stole|lied|lie|broke|fight|fought|hit|yell|yelled|forgot|"
    r"cheat|cheated|hid|hide|kick|kicked|threw|spill|spilled|ruin|ruined|"
    r"rude|naughty|bad|didn't share|did not share|didn't listen|did not listen)\b",
    re.IGNORECASE,
)
_PERSON_RES = (
    re.compile(
        r"\b([A-Z][a-zA-Z'-]{1,20})\s+(?:wants?|wished?|wishes|would like|"
        r"asked for|asks for|hopes? for|is getting|said|did|ate|broke|stole|"
        r"lied|forgot|hit|kicked|threw|yelled|hid)\b"
    ),
    re.compile(r"\bfor\s+([A-Z][a-zA-Z'-]{1,20})\b"),
)
_QUESTION_PERSON_RES = (
    re.compile(r"\b(?:does|did|is|was|has|have|will|would|could|should)\s+([A-Z][a-zA-Z'-]{1,20})\b"),
    re.compile(r"\b(?:about|for)\s+([A-Z][a-zA-Z'-]{1,20})\b"),
    re.compile(r"^([A-Z][a-zA-Z'-]{1,20})\b"),
)
_WORD_RE = re.compile(r"[a-z0-9']+")


class GatewayError(Exception):
    """Raised when the Sprites connector gateway cannot complete a call."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class StateStoreError(Exception):
    """Raised when the local state file cannot be parsed."""


def classify(text: str) -> str:
    if _WISH_RE.search(text):
        return "wish"
    if _NAUGHTY_RE.search(text):
        return "naughty"
    return "nice"


def extract_person(text: str) -> str:
    for pattern in _PERSON_RES:
        match = pattern.search(text)
        if match:
            return match.group(1)
    return "you"


def extract_question_person(question: str) -> str | None:
    for pattern in _QUESTION_PERSON_RES:
        match = pattern.search(question)
        if match:
            return match.group(1)
    return None


def _words(text: str) -> set[str]:
    return set(_WORD_RE.findall(text.lower()))


class PineconeGateway:
    """Minimal Pinecone Documents API client through the Sprites gateway."""

    def __init__(
        self,
        base_url: str | None = None,
        index: str | None = None,
        timeout: float = 10.0,
        retries: int = 3,
    ):
        self.base_url = (
            base_url or os.environ.get("PINECONE_GATEWAY") or DEFAULT_GATEWAY
        ).rstrip("/")
        self.index = index or os.environ.get("PINECONE_INDEX") or DEFAULT_INDEX
        self.timeout = timeout
        self.retries = retries

    def _call(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        retries: int | None = None,
    ) -> dict[str, Any]:
        attempts = self.retries if retries is None else retries
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {
            "X-Pinecone-Api-Version": API_VERSION,
            "Accept": "application/json",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        url = self.base_url + path
        last_error: GatewayError | None = None

        for attempt in range(attempts + 1):
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    raw = response.read().decode("utf-8")
                    if not raw:
                        return {}
                    try:
                        parsed = json.loads(raw)
                    except json.JSONDecodeError as exc:
                        raise GatewayError("gateway returned invalid JSON") from exc
                    return parsed if isinstance(parsed, dict) else {"value": parsed}
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                last_error = GatewayError(
                    f"gateway HTTP {exc.code}: {body[:200]}", status=exc.code
                )
                if exc.code in (502, 503, 504) and attempt < attempts:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                raise last_error from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = GatewayError(f"gateway error: {exc}")
                if attempt < attempts:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                raise last_error from exc

        raise last_error or GatewayError("gateway error")

    def describe_index(self) -> dict[str, Any]:
        return self._call("GET", f"/indexes/{self.index}")

    def create_index(self) -> dict[str, Any]:
        payload = {
            "name": self.index,
            "deployment": {
                "deployment_type": "managed",
                "cloud": "aws",
                "region": "us-east-1",
            },
            "schema": {
                "fields": {
                    "text": {"type": "string", "full_text_search": {}},
                }
            },
        }
        return self._call("POST", "/indexes", payload, retries=0)

    def upsert_document(self, document: dict[str, Any]) -> dict[str, Any]:
        path = f"/indexes/{self.index}/namespaces/{NAMESPACE}/documents/upsert"
        response = self._call("POST", path, {"documents": [document]})
        count = response.get("upserted_count")
        if not isinstance(count, int) or count < 1:
            raise GatewayError("unexpected upsert response")
        return response

    def search_documents(
        self,
        query: str,
        top_k: int = 5,
        filter_: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "score_by": [{"fields": ["text"], "query": query, "type": "text"}],
            "top_k": top_k,
            "include_fields": INCLUDE_FIELDS,
        }
        if filter_:
            payload["filter"] = filter_
        path = f"/indexes/{self.index}/namespaces/{NAMESPACE}/documents/search"
        response = self._call("POST", path, payload)
        matches = response.get("matches")
        if not isinstance(matches, list):
            raise GatewayError("unexpected search response")
        return matches


class StateStore:
    """Durable local JSON store for the Big Red Book summary."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def _read_state(self) -> dict[str, Any]:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {"records": [], "superseded": []}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise StateStoreError(f"cannot parse {self.path}") from exc
        if isinstance(data, list):
            records, superseded = data, []
        elif isinstance(data, dict):
            records = data.get("records", [])
            superseded = data.get("superseded", [])
        else:
            raise StateStoreError(f"unexpected state shape in {self.path}")
        if not isinstance(records, list) or not isinstance(superseded, list):
            raise StateStoreError(f"unexpected state shape in {self.path}")
        return {"records": records, "superseded": superseded}

    def _write_state(self, state: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(
            json.dumps(state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def load(self) -> list[dict[str, Any]]:
        return self._read_state()["records"]

    def load_state(self) -> dict[str, Any]:
        return self._read_state()

    def add(self, record: dict[str, Any]) -> None:
        with self._lock:
            state = self._read_state()
            state["records"].append(record)
            self._write_state(state)

    def mark_superseded(self, record_id: str) -> list[str]:
        with self._lock:
            state = self._read_state()
            if record_id not in state["superseded"]:
                state["superseded"].append(record_id)
            self._write_state(state)
            return list(state["superseded"])


class MistleMemory:
    """Santa agent: classify, remember in Pinecone, recall on demand."""

    def __init__(self, gateway: PineconeGateway, store: StateStore):
        self.gateway = gateway
        self.store = store
        self._tell_lock = threading.Lock()

    def _recent_state(self) -> dict[str, Any]:
        try:
            return self.store.load_state()
        except StateStoreError:
            return {"records": [], "superseded": []}

    def _superseded_ids(self) -> set[str]:
        return {str(item) for item in self._recent_state().get("superseded", [])}

    def _find_conflict(self, person: str, text: str) -> dict[str, Any] | None:
        superseded = self._superseded_ids()

        try:
            matches = self.gateway.search_documents(
                text, top_k=3, filter_={"person": person}
            )
        except GatewayError:
            matches = []

        for match in matches:
            if (
                str(match.get("_id")) not in superseded
                and str(match.get("person", "")).lower() == person.lower()
                and match.get("kind") == "wish"
                and match.get("text")
                and match.get("text") != text
            ):
                return {
                    "_id": match.get("_id"),
                    "text": match.get("text"),
                    "created_at": match.get("created_at"),
                    "source": "pinecone",
                }

        for record in reversed(self._recent_state().get("records", [])):
            if str(record.get("_id")) in superseded:
                continue
            if (
                str(record.get("person", "")).lower() == person.lower()
                and record.get("kind") == "wish"
                and record.get("text")
                and record.get("text") != text
            ):
                return {
                    "_id": record.get("_id"),
                    "text": record.get("text"),
                    "created_at": record.get("created_at"),
                    "source": "sprite-disk",
                }
        return None

    def _local_candidates(
        self, question: str, person: str | None
    ) -> list[dict[str, Any]]:
        state = self._recent_state()
        superseded = {str(item) for item in state.get("superseded", [])}
        query_words = _words(question)
        scored: list[tuple[int, str, dict[str, Any]]] = []
        for record in state.get("records", []):
            if str(record.get("_id")) in superseded:
                continue
            if person and str(record.get("person", "")).lower() != person.lower():
                continue
            haystack = f"{record.get('person', '')} {record.get('text', '')}"
            overlap = len(query_words & _words(haystack))
            if person or overlap > 0:
                scored.append((overlap, str(record.get("created_at", "")), record))
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in scored[:5]]

    def tell(self, text: str) -> dict[str, Any]:
        text = " ".join(text.split())
        if not text:
            raise ValueError("text is required")
        if len(text) > MAX_TEXT_LENGTH:
            raise ValueError(f"text must be at most {MAX_TEXT_LENGTH} characters")
        with self._tell_lock:
            return self._tell_locked(text)

    def _tell_locked(self, text: str) -> dict[str, Any]:
        kind = classify(text)
        person = extract_person(text)
        record = {
            "_id": "mem-" + uuid.uuid4().hex[:12],
            "text": text,
            "person": person,
            "kind": kind,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }

        conflict = self._find_conflict(person, text) if kind == "wish" else None

        try:
            self.gateway.upsert_document(record)
        except GatewayError:
            return {
                "ok": False,
                "degraded": True,
                "record": record,
                "stored": False,
                "state_saved": False,
                "reply": "OH NO! The scroll fell out of the sleigh! Try again in a moment.",
                "conflict": conflict,
            }

        try:
            self.store.add(record)
            state_saved = True
        except (OSError, StateStoreError):
            state_saved = False

        if conflict:
            reply = (
                f"Ho ho ho! I already have a wish for {person}: "
                f"\"{conflict['text'].rstrip('.')}\". "
                f"Is \"{text.rstrip('.')}\" an update, or a second wish?"
            )
        elif kind == "wish":
            reply = (
                f"Ho ho ho! I wrote that in the Big Red Book for {person}. "
                f"Anything else {person} is hoping for?"
            )
        elif kind == "naughty":
            reply = (
                f"Tsk tsk tsk. The elves wrote that down, {person}. "
                "Coal production is ahead of schedule this year."
            )
        else:
            reply = f"A gold star for that, {person}! The reindeer approve. Ho ho ho!"

        return {
            "ok": True,
            "degraded": False,
            "record": record,
            "stored": True,
            "state_saved": state_saved,
            "reply": reply,
            "conflict": conflict,
        }

    def resolve(self, new_id: str, old_id: str, action: str) -> dict[str, Any]:
        new_id = str(new_id).strip()
        old_id = str(old_id).strip()
        action = str(action).strip().lower()
        if not new_id or not old_id:
            raise ValueError("new_id and old_id are required")
        if action not in ("replace", "both"):
            raise ValueError("action must be replace or both")

        if action == "replace":
            try:
                self.store.mark_superseded(old_id)
            except (OSError, StateStoreError):
                return {
                    "ok": False,
                    "degraded": True,
                    "action": action,
                    "reply": "The elves could not update the Sprite disk. Try again in a moment.",
                }
            return {
                "ok": True,
                "degraded": False,
                "action": action,
                "superseded_id": old_id,
                "reply": (
                    "Done! The old wish is crossed out, and only the new one remains "
                    "in the Big Red Book. Ho ho ho!"
                ),
            }

        return {
            "ok": True,
            "degraded": False,
            "action": action,
            "reply": "Very well! Both wishes stay in the Big Red Book. Extra cookies for the reindeer!",
        }

    def ask(self, question: str) -> dict[str, Any]:
        question = " ".join(question.split())
        if not question:
            raise ValueError("question is required")
        if len(question) > MAX_TEXT_LENGTH:
            raise ValueError(f"question must be at most {MAX_TEXT_LENGTH} characters")

        gateway_ok = True
        try:
            matches = self.gateway.search_documents(question, top_k=5)
        except GatewayError:
            matches = []
            gateway_ok = False

        superseded = self._superseded_ids()
        person = extract_question_person(question)
        tagged_matches: list[dict[str, Any]] = []
        for match in matches:
            if str(match.get("_id")) in superseded:
                continue
            if person and str(match.get("person", "")).lower() != person.lower():
                continue
            item = dict(match)
            item["_source"] = "pinecone"
            tagged_matches.append(item)

        local = []
        for record in self._local_candidates(question, person):
            item = dict(record)
            item["_source"] = "sprite-disk"
            local.append(item)

        merged: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in tagged_matches + local:
            text_key = str(item.get("text", "")).strip().lower()
            key = text_key or str(item.get("_id") or "")
            if not key or key in seen:
                continue
            seen.add(key)
            merged.append(item)

        cleaned = [
            {
                "_id": match.get("_id"),
                "person": match.get("person", "someone"),
                "kind": match.get("kind", "note"),
                "text": match.get("text", ""),
                "created_at": match.get("created_at", ""),
                "_score": match.get("_score"),
                "source": match.get("_source", "pinecone"),
            }
            for match in merged[:5]
        ]

        if not cleaned:
            if not gateway_ok:
                return {
                    "ok": False,
                    "degraded": True,
                    "matches": [],
                    "reply": "The crystal snow globe is cloudy right now. Try again in a moment.",
                }
            return {
                "ok": True,
                "degraded": False,
                "matches": [],
                "reply": (
                    f"I thumbed through the Big Red Book and found nothing about "
                    f"\"{question}\" yet. Tell Santa first!"
                ),
            }

        parts = [
            f"{item['person']} ({item['kind']}): {item['text'].rstrip('.')}"
            for item in cleaned[:3]
        ]
        reply = "Santa checked the Big Red Book: " + "; ".join(parts) + ". Ho ho ho!"
        return {
            "ok": True,
            "degraded": not gateway_ok,
            "matches": cleaned,
            "reply": reply,
        }

    def list_entries(self) -> list[dict[str, Any]]:
        state = self._recent_state()
        superseded = {str(item) for item in state.get("superseded", [])}
        records = [
            record
            for record in state.get("records", [])
            if str(record.get("_id")) not in superseded
        ]
        return list(reversed(records[-MAX_MEMORIES:]))
