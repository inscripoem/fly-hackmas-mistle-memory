#!/usr/bin/env python3
"""Create the Pinecone document index through the Sprites gateway, idempotently."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from santa import GatewayError, PineconeGateway  # noqa: E402

SAMPLE_DOCUMENTS = [
    {
        "_id": "seed-1",
        "text": "Ellie wants a Lego set for Christmas.",
        "person": "Ellie",
        "kind": "wish",
        "created_at": "2026-12-29T00:00:00+00:00",
    }
]


def ensure_index(gateway: PineconeGateway, wait_seconds: int = 90) -> dict:
    try:
        info = gateway.describe_index()
        print(json.dumps({"index": gateway.index, "status": "exists", "detail": info}))
        return info
    except GatewayError as exc:
        if exc.status != 404:
            raise

    created = gateway.create_index()
    print(json.dumps({"index": gateway.index, "status": "created", "detail": created}))

    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        try:
            info = gateway.describe_index()
        except GatewayError:
            time.sleep(2)
            continue
        ready = info.get("status", {}).get("ready")
        if ready:
            print(json.dumps({"index": gateway.index, "status": "ready"}))
            return info
        time.sleep(2)
    raise SystemExit("index did not become ready within timeout")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", action="store_true", help="upsert one sample document")
    parser.add_argument("--wait", type=int, default=90, help="seconds to wait for index ready")
    args = parser.parse_args()

    gateway = PineconeGateway()
    ensure_index(gateway, wait_seconds=args.wait)
    if args.seed:
        for document in SAMPLE_DOCUMENTS:
            result = gateway.upsert_document(document)
            print(json.dumps({"upserted": document["_id"], "result": result}))


if __name__ == "__main__":
    main()
