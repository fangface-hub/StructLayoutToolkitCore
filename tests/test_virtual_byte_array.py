"""Tests for sltcore.virtual_byte_array."""
import pytest

from sltcore import virtual_bytearray


def test_virtual_byte_array_reads_and_flattens_nested_values():
    source = bytearray(b"def")
    value = virtual_bytearray([b"abc", virtual_bytearray([source])])

    assert len(value) == 6
    assert value[2] == ord("c")
    assert value[-1] == ord("f")
    assert list(value) == list(b"abcdef")
    assert repr(value) == "virtual_bytearray(length=6, chunks=2)"

    source[0] = ord("X")
    assert value.to_bytes() == b"abcXef"


def test_virtual_byte_array_step_one_slice_is_zero_copy():
    source = bytearray(b"abcdef")
    value = virtual_bytearray([source])
    sliced = value[1:5]

    assert isinstance(sliced, virtual_bytearray)
    assert sliced.to_bytes() == b"bcde"
    source[1] = ord("X")
    assert sliced[0] == ord("X")


def test_virtual_byte_array_non_unit_slice_materializes():
    source = bytearray(b"abcdef")
    value = virtual_bytearray([source])
    sliced = value[::2]

    assert sliced.to_bytes() == b"ace"
    source[0] = ord("X")
    assert sliced.to_bytes() == b"ace"


def test_virtual_byte_array_converts_and_rejects_invalid_inputs():
    value = virtual_bytearray([b"abc", bytearray(b"def")])

    assert value.to_bytes() == b"abcdef"
    assert value.to_bytearray() == bytearray(b"abcdef")
    with pytest.raises(TypeError):
        virtual_bytearray(["abc"])
    with pytest.raises(IndexError):
        _ = value[6]
    with pytest.raises(TypeError):
        _ = value["1"]


def test_virtual_byte_array_writes_underlying_bytearray_chunks():
    first = bytearray(b"abc")
    second = bytearray(b"def")
    value = virtual_bytearray([first, second])

    value.write_byte(2, ord("Z"))
    value.write_slice(1, b"12345")

    assert first == bytearray(b"a12")
    assert second == bytearray(b"345")
    assert value.to_bytes() == b"a12345"


def test_virtual_byte_array_write_slice_accepts_virtual_bytearray():
    destination = virtual_bytearray([bytearray(b"abcdef")])
    source = virtual_bytearray([b"12", bytearray(b"34")])

    destination.write_slice(1, source)

    assert destination.to_bytes() == b"a1234f"


def test_virtual_byte_array_writes_reject_immutable_chunks_atomically():
    first = bytearray(b"abc")
    value = virtual_bytearray([first, b"def"])

    with pytest.raises(TypeError):
        value.write_slice(1, b"12345")

    assert value.to_bytes() == b"abcdef"


def test_virtual_byte_array_writes_validate_ranges_and_values():
    value = virtual_bytearray([bytearray(b"abc")])

    with pytest.raises(IndexError):
        value.write_byte(3, 0)
    with pytest.raises(ValueError):
        value.write_byte(0, 256)
    with pytest.raises(IndexError):
        value.write_slice(2, b"123")
    with pytest.raises(IndexError):
        value.write_slice(-1, b"1")


def test_extended_slice_returns_copy():
    buf = bytearray(b"abcd")
    vba = virtual_bytearray([buf])
    stepped = vba[::-1]
    assert stepped.to_bytes() == b"dcba"
    buf[0] = ord("z")
    assert stepped.to_bytes() == b"dcba"
