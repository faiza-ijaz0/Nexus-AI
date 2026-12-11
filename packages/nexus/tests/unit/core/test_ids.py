"""Tests for UUIDv7 generation (RFC 9562)."""

import threading
import uuid
from collections.abc import Callable, Iterator
from itertools import count

import pytest

from nexus.core.domain import ids
from nexus.core.domain.ids import (
    MAX_TIMESTAMP_MS,
    UuidV7Generator,
    is_uuid7,
    new_id,
    uuid7_timestamp_ms,
)

FIXED_MS = 1_765_000_000_000  # 2025-12-06, an arbitrary fixed instant


def _fixed_clock(value: int = FIXED_MS) -> Callable[[], int]:
    return lambda: value


def _sequence_clock(values: list[int]) -> Callable[[], int]:
    iterator: Iterator[int] = iter(values)
    return lambda: next(iterator)


def test_new_id_is_version_7_with_rfc_variant() -> None:
    value = new_id()
    assert value.version == 7
    assert value.variant == uuid.RFC_4122
    assert is_uuid7(value)


def test_embedded_timestamp_matches_clock() -> None:
    generator = UuidV7Generator(clock_ms=_fixed_clock())
    assert uuid7_timestamp_ms(generator.new()) == FIXED_MS


def test_ids_are_strictly_increasing_within_one_millisecond() -> None:
    generator = UuidV7Generator(clock_ms=_fixed_clock())
    generated = [generator.new() for _ in range(5_000)]
    assert generated == sorted(generated)
    assert len(set(generated)) == len(generated)
    assert {uuid7_timestamp_ms(v) for v in generated} == {FIXED_MS}


def test_byte_order_matches_generation_order() -> None:
    generator = UuidV7Generator(clock_ms=_fixed_clock())
    generated = [generator.new() for _ in range(1_000)]
    assert [v.bytes for v in generated] == sorted(v.bytes for v in generated)


def test_ordering_survives_clock_moving_backwards() -> None:
    generator = UuidV7Generator(clock_ms=_sequence_clock([FIXED_MS, FIXED_MS - 5_000, FIXED_MS]))
    first, second, third = generator.new(), generator.new(), generator.new()
    assert first < second < third
    assert uuid7_timestamp_ms(second) == FIXED_MS  # never goes back in time


def test_new_millisecond_produces_later_ids() -> None:
    generator = UuidV7Generator(clock_ms=_sequence_clock([FIXED_MS, FIXED_MS + 1]))
    first, second = generator.new(), generator.new()
    assert first < second
    assert uuid7_timestamp_ms(second) == FIXED_MS + 1


def test_counter_exhaustion_borrows_next_millisecond() -> None:
    generator = UuidV7Generator(clock_ms=_fixed_clock())
    first = generator.new()
    generator._counter = ids._COUNTER_MAX  # simulate exhaustion within the millisecond
    second = generator.new()
    assert first < second
    assert uuid7_timestamp_ms(second) == FIXED_MS + 1


def test_counter_seed_leaves_headroom() -> None:
    requested: list[int] = []

    def recording_randbits(bits: int) -> int:
        requested.append(bits)
        return (1 << bits) - 1  # worst case: maximum seed

    generator = UuidV7Generator(clock_ms=_fixed_clock(), randbits=recording_randbits)
    generator.new()
    assert requested == [41, 32]
    assert generator._counter < ids._COUNTER_MAX


@pytest.mark.parametrize("bad_clock", [-1, MAX_TIMESTAMP_MS + 1])
def test_out_of_range_clock_is_rejected(bad_clock: int) -> None:
    generator = UuidV7Generator(clock_ms=_fixed_clock(bad_clock))
    with pytest.raises(ValueError, match="48-bit"):
        generator.new()


def test_timestamp_range_exhaustion_raises() -> None:
    generator = UuidV7Generator(clock_ms=_fixed_clock(MAX_TIMESTAMP_MS))
    generator.new()
    generator._counter = ids._COUNTER_MAX
    with pytest.raises(OverflowError):
        generator.new()


def test_ids_are_unique_and_monotonic_across_threads() -> None:
    generator = UuidV7Generator()
    results: list[list[uuid.UUID]] = [[] for _ in range(8)]

    def worker(slot: int) -> None:
        results[slot].extend(generator.new() for _ in range(2_000))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    everything = [value for chunk in results for value in chunk]
    assert len(set(everything)) == len(everything)
    for chunk in results:
        assert chunk == sorted(chunk)  # each thread observes increasing IDs


def test_random_tail_differs_between_generators() -> None:
    counter = count()
    a = UuidV7Generator(clock_ms=_fixed_clock(), randbits=lambda b: next(counter) % (1 << b))
    b = UuidV7Generator(clock_ms=_fixed_clock())
    assert a.new() != b.new()


@pytest.mark.parametrize("other", [uuid.uuid4(), uuid.uuid1(), uuid.UUID(int=0)])
def test_non_v7_uuids_are_rejected(other: uuid.UUID) -> None:
    assert not is_uuid7(other)
    with pytest.raises(ValueError, match="version 7"):
        uuid7_timestamp_ms(other)
