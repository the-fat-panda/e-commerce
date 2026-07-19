"""Identifier and slug helpers.

Ids are short, URL-safe, time-ordered-ish tokens. They are not meant to be
cryptographically unguessable — for a store backend a compact unique handle is
enough, and keeping them short makes logs and test output readable.
"""

from __future__ import annotations

import itertools
import re
import secrets
import threading

_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"
_counter = itertools.count(1)
_counter_lock = threading.Lock()


def _next_seq() -> int:
    with _counter_lock:
        return next(_counter)


def new_id(prefix: str = "") -> str:
    """Return a new unique identifier, optionally namespaced by *prefix*.

    The token combines a monotonically increasing sequence number with a few
    random characters, giving values that are both unique within a process and
    roughly sortable by creation order.
    """
    seq = _next_seq()
    tail = "".join(secrets.choice(_ALPHABET) for _ in range(4))
    token = f"{seq:06d}{tail}"
    return f"{prefix}_{token}" if prefix else token


_slug_strip = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    """Turn arbitrary text into a lowercase, hyphen-separated slug."""
    lowered = text.strip().lower()
    slug = _slug_strip.sub("-", lowered)
    return slug.strip("-")
