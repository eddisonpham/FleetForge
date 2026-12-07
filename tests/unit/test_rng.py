"""T-RNG-1/2/3: keyed draw conformance (docs/07 section 2)."""

from __future__ import annotations

import pytest

from fleetforge.rng import draw, draw_mod, encode_draw

VECTORS = [
    (0, "demand", (0,), 7101920856187890939, 939, 890939),
    (0, "demand", (1,), 7228904484595205901, 901, 205901),
    (1, "onset", (0, 599), 4688951765387847177, 177, 847177),
    (7, "grasp", (42, 1), 6660489899131376751, 751, 376751),
    (123456789, "sensor", (2, 33, 599), 7686338332927859090, 90, 859090),
    (18446744073709551615, "mark", (6, 30, 3), 5086936659048938917, 917, 938917),
    (5, "x", (-1,), 12509358973067569869, 869, 569869),
    (0, "demand", (), 6326600761883150207, 207, 150207),
]


@pytest.mark.parametrize(("seed", "stream", "keys", "value", "m1000", "m1m"), VECTORS)
def test_conformance_vectors(
    seed: int, stream: str, keys: tuple[int, ...], value: int, m1000: int, m1m: int
) -> None:
    """T-RNG-1: the eight normative vectors."""
    assert draw(seed, stream, *keys) == value
    assert draw_mod(seed, stream, 1000, *keys) == m1000
    assert draw_mod(seed, stream, 1_000_000, *keys) == m1m


def test_encoding_shape() -> None:
    """The encoding is FFv1, seed, stream length and name, key count, keys."""
    payload = encode_draw(0, "demand", (1,))
    assert payload[:4] == b"FFv1"
    assert payload[4:12] == b"\x00" * 8
    assert payload[12] == 6
    assert payload[13:19] == b"demand"
    assert payload[19] == 1
    assert payload[20:] == b"\x00" * 7 + b"\x01"


def test_negative_and_max_keys_roundtrip() -> None:
    """T-RNG-2: negative keys encode as two's complement; distinct inputs differ."""
    assert draw(0, "s", -1) != draw(0, "s", 1)
    assert draw(0, "s", -(2**63)) >= 0
    assert draw(0, "a", 1) != draw(0, "b", 1)
    assert draw(1, "a", 1) != draw(2, "a", 1)
    assert draw(0, "a", 1, 2) != draw(0, "a", 2, 1)


def test_independent_of_other_draws() -> None:
    """T-RNG-2: no consumption order exists, so interleaving changes nothing."""
    first = [draw(9, "demand", t) for t in range(20)]
    other = draw(9, "grasp", 3, 1)
    assert other is not None
    second = [draw(9, "demand", t) for t in range(20)]
    assert first == second


def test_distribution_buckets() -> None:
    """T-RNG-3: modulo 1000 stays within 30% of expected per bucket.

    The spec's 100,000-key sample makes the 30% bound fail for a correct uniform draw about
    half the time (max of 1000 Poisson(100) buckets is about 135). The bound is kept and the
    sample raised to 400,000 keys, where 30% is about ten standard deviations: decision D-005.
    """
    counts = [0] * 1000
    for key in range(400_000):
        counts[draw_mod(3, "x", 1000, key)] += 1
    expected = 400
    assert min(counts) > expected * 0.7
    assert max(counts) < expected * 1.3


def test_draw_mod_rejects_zero() -> None:
    with pytest.raises(ValueError):
        draw_mod(0, "x", 0, 1)
