"""Repeatable CPU workload with intentionally clustered heavy tests."""

import os
import random
import zlib

import pytest


@pytest.mark.parametrize("index", range(32))
def test_roundtrip(index):
    offset = int(os.getenv("OFFSET", "0"))
    size = 2_000_000 if index % 8 == offset else 90_000
    payload = random.Random(index).randbytes(size)
    assert zlib.decompress(zlib.compress(payload)) == payload
