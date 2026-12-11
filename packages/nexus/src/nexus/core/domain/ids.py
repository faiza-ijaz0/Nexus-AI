"""Time-ordered UUIDv7 identifiers (RFC 9562), implemented with the standard library.

PostgreSQL 17 has no native ``uuidv7()`` and Python's ``uuid.uuid7`` only arrives in 3.14,
so IDs are generated here (PROJECT_PLAN.md §5.5).

Bit layout (most significant first)::

    48 bits  unix_ts_ms      milliseconds since the Unix epoch
     4 bits  version         0b0111
    12 bits  rand_a          high 12 bits of a per-millisecond counter
     2 bits  variant         0b10 (RFC 9562)
    62 bits  rand_b          low 30 counter bits + 32 random bits

Monotonicity follows RFC 9562 §6.2 method 1 (fixed-length dedicated counter): within one
millisecond, or when the clock moves backwards, the 42-bit counter is incremented instead of
re-randomized, so IDs from one generator are strictly increasing. The counter is seeded with
41 random bits each new millisecond, leaving headroom for at least 2**41 IDs per millisecond;
on exhaustion the generator borrows the next millisecond.
"""

from __future__ import annotations

import secrets
import threading
import time
from collections.abc import Callable
from uuid import RFC_4122, UUID

__all__ = ["UuidV7Generator", "is_uuid7", "new_id", "uuid7_timestamp_ms"]

MAX_TIMESTAMP_MS = (1 << 48) - 1
_COUNTER_BITS = 42
_COUNTER_MAX = (1 << _COUNTER_BITS) - 1
_COUNTER_SEED_BITS = 41
_COUNTER_LOW_BITS = 30
_COUNTER_LOW_MASK = (1 << _COUNTER_LOW_BITS) - 1
_RANDOM_TAIL_BITS = 32
_VERSION = 0x7
_VARIANT = 0b10


def _system_clock_ms() -> int:
    return time.time_ns() // 1_000_000


class UuidV7Generator:
    """Thread-safe, monotonic UUIDv7 generator.

    ``clock_ms`` and ``randbits`` are injectable for deterministic tests; production code
    uses the module-level :func:`new_id`.
    """

    def __init__(
        self,
        clock_ms: Callable[[], int] = _system_clock_ms,
        randbits: Callable[[int], int] = secrets.randbits,
    ) -> None:
        self._clock_ms = clock_ms
        self._randbits = randbits
        self._lock = threading.Lock()
        self._last_ms = -1
        self._counter = 0

    def new(self) -> UUID:
        with self._lock:
            now = self._clock_ms()
            if not 0 <= now <= MAX_TIMESTAMP_MS:
                raise ValueError("clock value is outside the 48-bit UUIDv7 timestamp range")
            if now > self._last_ms:
                self._last_ms = now
                self._counter = self._randbits(_COUNTER_SEED_BITS)
            else:
                # Same millisecond, or the clock moved backwards: count to stay ordered.
                self._counter += 1
                if self._counter > _COUNTER_MAX:
                    if self._last_ms >= MAX_TIMESTAMP_MS:
                        raise OverflowError("UUIDv7 timestamp range exhausted")
                    self._last_ms += 1
                    self._counter = self._randbits(_COUNTER_SEED_BITS)
            timestamp_ms = self._last_ms
            counter = self._counter
            tail = self._randbits(_RANDOM_TAIL_BITS)

        value = (
            (timestamp_ms << 80)
            | (_VERSION << 76)
            | ((counter >> _COUNTER_LOW_BITS) << 64)
            | (_VARIANT << 62)
            | ((counter & _COUNTER_LOW_MASK) << _RANDOM_TAIL_BITS)
            | tail
        )
        return UUID(int=value)


_default_generator = UuidV7Generator()


def new_id() -> UUID:
    """Return a new UUIDv7 from the process-wide monotonic generator."""
    return _default_generator.new()


def is_uuid7(value: UUID) -> bool:
    """Return True if ``value`` is an RFC 9562 version 7 UUID."""
    return value.version == _VERSION and value.variant == RFC_4122


def uuid7_timestamp_ms(value: UUID) -> int:
    """Return the Unix timestamp in milliseconds embedded in a UUIDv7."""
    if not is_uuid7(value):
        raise ValueError("not a version 7 UUID")
    return value.int >> 80
