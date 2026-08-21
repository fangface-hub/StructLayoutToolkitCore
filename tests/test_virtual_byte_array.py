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
