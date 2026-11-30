#!/usr/bin/env python3
"""Canonical intent ids for retried operations.

An intent id is derived from the *promise* -- the bounds a counterparty can
hold you to -- not from the *attempt*. Same bounds, same id, across process
restarts and transports.

Rules:
  * refuse volatile fields (attempt, nonce, timestamps, fill data)
  * refuse binary floats; use decimal strings so every language agrees
  * canonical JSON: sorted keys, no whitespace, UTF-8

Run with --self-test to check the properties the id depends on.
"""
import hashlib
import json
import sys

VOLATILE = frozenset({
    "attempt", "attempt_id", "attempt_number", "nonce", "request_id",
    "timestamp", "sent_at", "received_at", "fill_price", "fill_time",
    "filled_quantity",
})


class IntentError(ValueError):
    """The payload contains something that is not part of an intent."""


def _check(value, path="intent"):
    if isinstance(value, float):
        raise IntentError(
            f"{path}: binary float is not canonical; pass a decimal string"
        )
    if isinstance(value, dict):
        for key, child in value.items():
            if key in VOLATILE:
                raise IntentError(
                    f"{path}.{key}: volatile field is not part of intent"
                )
            _check(child, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            _check(child, f"{path}[{index}]")


def intent_id(payload: dict, version: int = 1) -> str:
    """Return a stable id for the promise described by payload."""
    if not isinstance(payload, dict):
        raise IntentError("intent payload must be a mapping")
    _check(payload)
    body = json.dumps(
        {"v": version, "intent": payload},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return "intent_" + digest


def _self_test():
    trade = {
        "venue": "example",
        "pair": "ETH/USD",
        "side": "buy",
        "quantity_cap": "1.5",
        "max_price": "3200.00",
        "expires_at": "2026-11-30T15:00:00Z",
    }
    reordered = dict(reversed(list(trade.items())))
    assert intent_id(trade) == intent_id(reordered), "key order must not matter"

    later = dict(trade, expires_at="2026-11-30T16:00:00Z")
    assert intent_id(trade) != intent_id(later), "a changed bound is a new intent"

    for bad in ({"attempt": 2}, {"fill_price": "3199.20"}, {"max_price": 3200.0}):
        try:
            intent_id(dict(trade, **bad))
        except IntentError:
            pass
        else:
            raise AssertionError(f"should refuse {bad!r}")

    print("self-test ok:", intent_id(trade))


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        _self_test()
    else:
        print("usage: intent_id.py --self-test", file=sys.stderr)
        sys.exit(2)
