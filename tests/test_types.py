"""Tests for sltcore.types."""
import json
import math

import pytest

from sltcore.types import Info, InfoSize
from sltcore.virtual_byte_array import virtual_bytearray


def test_infosize_normalization():
    """Test InfoSize normalization of bits to bytes."""
    # 10 bits should become 1 byte and 2 bits
    size = InfoSize(0, 10)
    assert size.byte == 1
    assert size.bit == 2

    # 16 bits should become 2 bytes and 0 bits
    size = InfoSize(1, 8)
    assert size.byte == 2
    assert size.bit == 0


def test_infosize_bits_property():
    """Test the bits property of InfoSize."""
    size = InfoSize(2, 3)
    assert size.bits == 19  # 2 * 8 + 3


def test_infosize_bytes_property():
    """Test the bytes property of InfoSize (rounding up)."""
    assert InfoSize(1, 0).bytes == 1
    assert InfoSize(1, 1).bytes == 2
    assert InfoSize(1, 7).bytes == 2


def test_infosize_hex_digits():
    """Test the hex_digits property."""
    assert InfoSize(1, 0).hex_digits == 2  # 8 bits / 4
    assert InfoSize(2, 0).hex_digits == 4  # 16 bits / 4


def test_infosize_mask():
    """Test the mask property."""
    assert InfoSize(0, 3).mask == 0b111
    assert InfoSize(1, 0).mask == 0xFF


def test_infosize_arithmetic():
    """Test addition, subtraction, multiplication, and division of InfoSize."""
    s1 = InfoSize(1, 2)
    s2 = InfoSize(0, 7)

    # Addition
    added = s1 + s2
    assert added.bits == s1.bits + s2.bits

    # Subtraction
    subbed = s1 - s2
    assert subbed.bits == s1.bits - s2.bits

    # Multiplication
    scaled = s1 * 3
    assert scaled.bits == s1.bits * 3

    scaled_right = 2 * s1
    assert scaled_right.bits == s1.bits * 2

    # Division
    halved = s1 / 2
    assert halved.bits == s1.bits // 2

    with pytest.raises(ValueError):
        _ = s2 - s1


def test_infosize_align_to_returns_gap_to_next_boundary():
    """InfoSize.align_to should return the padding gap as InfoSize."""
    assert InfoSize(3, 4).align_to(32) == InfoSize(0, 4)
    assert InfoSize(5, 0).align_to(32) == InfoSize(3, 0)


def test_infosize_align_to_returns_zero_when_already_aligned():
    """Aligned positions should produce zero-size gap."""
    assert InfoSize(4, 0).align_to(32) == InfoSize(0, 0)
    assert InfoSize(2, 0).align_to(16) == InfoSize(0, 0)


@pytest.mark.parametrize("boundary", [0, -8, 3, 12])
def test_infosize_align_to_rejects_invalid_boundaries(boundary):
    """Boundary must be a positive power of two."""
    with pytest.raises(ValueError):
        _ = InfoSize(1, 0).align_to(boundary)


def test_infosize_json_roundtrip():
    """InfoSize should round-trip via JSON."""
    original = InfoSize(1, 10)
    restored = InfoSize.from_json(original.to_json())

    assert restored == original
    assert restored.byte == original.byte
    assert restored.bit == original.bit


def test_infosize_dict_roundtrip():
    """InfoSize should round-trip via dict payloads."""
    original = InfoSize(2, 9)

    restored = InfoSize.from_dict(original.to_dict())

    assert restored == original
    assert restored.byte == original.byte
    assert restored.bit == original.bit


def test_infosize_serialize_deserialize_roundtrip():
    """InfoSize should round-trip via serialize/deserialize interface."""
    original = InfoSize(3, 5)

    serialized = original.serialize()
    payload = json.loads(serialized)
    restored = InfoSize.deserialize(serialized)

    assert payload["__type__"] == "InfoSize"
    assert restored == original
    assert restored.byte == original.byte
    assert restored.bit == original.bit


def test_info_to_signed_int():
    """Test signed integer conversion."""
    # 8-bit signed
    info = Info(0xFF, InfoSize(1, 0))
    assert info.to_signed_int == -1

    info = Info(0x7F, InfoSize(1, 0))
    assert info.to_signed_int == 127

    # 4-bit signed
    info = Info(0b1111, InfoSize(0, 4))
    assert info.to_signed_int == -1

    info = Info(0b0111, InfoSize(0, 4))
    assert info.to_signed_int == 7


def test_info_to_bytes():
    """Test conversion to bytes object."""
    info = Info(0xAABB, InfoSize(2, 0))
    assert info.to_bytes == b'\xaa\xbb'


def test_info_to_float_16():
    """Test 16-bit float conversion."""
    # 0.0
    assert Info(0x0000, InfoSize(0, 16)).to_float == 0.0
    # 1.0 (sign=0, exp=15, fraction=0) -> 0 01111 0000000000 -> 0x3C00
    assert Info(0x3C00, InfoSize(0, 16)).to_float == 1.0


def test_info_to_float_32():
    """Test 32-bit float conversion."""
    # 1.0 (sign=0, exp=127, fraction=0) -> 0x3F800000
    assert Info(0x3F800000, InfoSize(0, 32)).to_float == 1.0


def test_info_to_float_64():
    """Test 64-bit float conversion."""
    # 1.0 (sign=0, exp=1023, fraction=0) -> 0x3FF0000000000000
    assert Info(0x3FF0000000000000, InfoSize(0, 64)).to_float == 1.0


def test_info_scale_applies_to_integer_widths():
    """Scaled integer widths should convert through the scale factor."""
    info = Info(10, InfoSize(0, 10), scale=0.5)

    assert info.to_float == 5.0
    assert info.to_int == 5


def test_info_from_float_uses_scale_for_integer_widths():
    """Scaled from_float should quantize through the scale factor."""
    size = InfoSize(0, 10)
    info = Info.from_float(5.0, size, scale=0.5)

    assert info.raw_value == 10
    assert info.scale == 0.5
    assert info.to_float == 5.0


def test_info_byte_swap():
    """Test the byte_swap property."""
    # 2 bytes swap
    info = Info(0xAABB, InfoSize(2, 0), scale=0.25)
    swapped = info.byte_swap
    assert swapped.raw_value == 0xBBAA
    assert swapped.info_size == info.info_size
    assert swapped.scale == info.scale

    # 4 bytes swap
    info = Info(0x11223344, InfoSize(4, 0))
    swapped = info.byte_swap
    assert swapped.raw_value == 0x44332211

    # Check that it doesn't affect original
    assert info.raw_value == 0x11223344


def test_info_from_signed_int():
    """Test Info.from_signed_int class method."""
    size = InfoSize(0, 4)
    # Should mask to 4 bits
    info = Info.from_signed_int(0xFF, size)
    assert info.raw_value == 0x0F
    assert info.info_size == size


def test_info_from_signed_int_uses_two_complement_for_negative_values():
    """Negative values should be encoded as two's complement within the size."""
    size = InfoSize(0, 8)

    info = Info.from_signed_int(-1, size)
    assert info.raw_value == 0xFF
    assert info.to_signed_int == -1

    info = Info.from_signed_int(-128, size)
    assert info.raw_value == 0x80
    assert info.to_signed_int == -128


def test_info_from_unsigned_int_masks_to_size():
    """Info.from_unsigned_int should keep only the requested bit width."""
    size = InfoSize(0, 4)

    info = Info.from_unsigned_int(0xFF, size)
    assert info.raw_value == 0x0F
    assert info.info_size == size
    assert info.to_unsigned_int == 0x0F


def test_info_from_unsigned_int_preserves_small_values():
    """Small unsigned values should remain unchanged when they fit the size."""
    size = InfoSize(0, 8)

    info = Info.from_unsigned_int(0x7A, size)
    assert info.raw_value == 0x7A
    assert info.to_unsigned_int == 0x7A


def test_info_from_bool():
    """Test Info.from_bool class method."""
    size = InfoSize(0, 1)

    true_info = Info.from_bool(True, size)
    assert true_info.raw_value == 0x01
    assert true_info.info_size == size
    assert true_info.to_bool is True

    false_info = Info.from_bool(False, size)
    assert false_info.raw_value == 0x00
    assert false_info.info_size == size
    assert false_info.to_bool is False


def test_info_from_bytes():
    """Test Info.from_bytes class method."""
    size = InfoSize(2, 0)
    buf = b'\xAA\xBB\xCC'
    info = Info.from_bytes(buf, size)
    assert isinstance(info.raw_value, bytearray)
    assert info.raw_value == bytearray([0xAA, 0xBB, 0xCC])
    assert info.info_size == size


def test_info_from_bytearray():
    """Test Info.from_bytearray class method."""
    size = InfoSize(1, 0)
    buf = bytearray([0xDD, 0xEE])
    info = Info.from_bytearray(buf, size)
    assert isinstance(info.raw_value, bytearray)
    assert info.raw_value == bytearray([0xDD, 0xEE])
    assert info.info_size == size


def test_info_from_bytearray_returns_copy_for_byte_aligned_size():
    """Byte-aligned from_bytearray should keep a copy, not source reference."""
    size = InfoSize(2, 0)
    source = bytearray([0x10, 0x20])

    info = Info.from_bytearray(source, size)
    source[0] = 0xFF

    assert info.raw_value == bytearray([0x10, 0x20])


def test_info_supports_virtual_bytearray_raw_value():
    """Info should read and serialize a virtual bytearray raw value."""
    raw_value = virtual_bytearray([b"\x12", bytearray(b"\x34")])
    info = Info(raw_value, InfoSize(2, 0))

    assert info.to_unsigned_int == 0x1234
    assert info.to_bytes == b"\x12\x34"

    payload = json.loads(info.serialize())
    assert payload["raw_value"] == {"type": "bytearray", "value": "1234"}


def test_info_virtual_bytearray_conversions_are_zero_copy_when_possible():
    """Virtual bytearray conversions should preserve the source view."""
    source = bytearray(b"\x12\x34\x56")
    raw_value = virtual_bytearray([source])
    info = Info.from_virtual_bytearray(raw_value, InfoSize(2, 0))

    assert info.raw_value is raw_value
    result = info.to_virtual_bytearray
    source[0] = 0xAA

    assert result.to_bytes() == b"\xAA\x34"


def test_info_to_virtual_bytearray_from_integer():
    """Integer raw values should convert to a virtual bytearray."""
    info = Info(0x1234, InfoSize(2, 0))

    result = info.to_virtual_bytearray

    assert isinstance(result, virtual_bytearray)
    assert result.to_bytes() == b"\x12\x34"


def test_info_from_float():
    """Test Info.from_float class method."""
    # 32-bit float 1.0
    size = InfoSize(0, 32)
    info = Info.from_float(1.0, size)
    assert info.raw_value == 0x3F800000

    # Round trip
    assert info.to_float == 1.0


def test_info_from_float_special_values():
    """Test Info.from_float with special values like infinity and NaN."""
    # Infinity
    info_inf = Info.from_float(float('inf'), InfoSize(0, 32))
    assert info_inf.to_float == float('inf')

    # Negative Infinity
    info_ninf = Info.from_float(float('-inf'), InfoSize(0, 32))
    assert info_ninf.to_float == float('-inf')

    # NaN (Note: NaN != NaN, so we check using math.isnan)
    info_nan = Info.from_float(float('nan'), InfoSize(0, 32))
    assert math.isnan(info_nan.to_float)


def test_info_from_float_zero():
    """Test Info.from_float with zero values."""
    info_pos_zero = Info.from_float(0.0, InfoSize(0, 32))
    assert info_pos_zero.raw_value == 0x00000000

    info_neg_zero = Info.from_float(-0.0, InfoSize(0, 32))
    # In IEEE 754, -0.0 has the sign bit set
    assert info_neg_zero.raw_value == 0x80000000


def test_info_json_roundtrip_with_int_raw_value():
    """Info with integer raw_value should round-trip via JSON."""
    original = Info.from_unsigned_int(0x2A, InfoSize(0, 8), scale=0.5)

    restored = Info.from_json(original.to_json())

    assert restored == original
    assert isinstance(restored.raw_value, int)


def test_info_dict_roundtrip_with_int_raw_value():
    """Info with integer raw_value should round-trip via dict payloads."""
    original = Info.from_unsigned_int(0x2A, InfoSize(0, 8), scale=0.5)

    restored = Info.from_dict(original.to_dict())

    assert restored == original
    assert isinstance(restored.raw_value, int)


def test_info_serialize_deserialize_roundtrip_with_int_raw_value():
    """Info int payload should round-trip via serialize/deserialize."""
    original = Info.from_unsigned_int(0x2A, InfoSize(0, 8), scale=0.5)

    serialized = original.serialize()
    payload = json.loads(serialized)
    restored = Info.deserialize(serialized)

    assert payload["__type__"] == "Info"
    assert restored == original
    assert isinstance(restored.raw_value, int)


def test_info_json_roundtrip_with_bytearray_raw_value():
    """Info with bytearray raw_value should round-trip via JSON."""
    original = Info.from_bytearray(bytearray([0xAA, 0xBB]),
                                   InfoSize(2, 0),
                                   scale=2.0)

    restored = Info.from_json(original.to_json())

    assert restored == original
    assert isinstance(restored.raw_value, bytearray)


def test_info_dict_roundtrip_with_bytearray_raw_value():
    """Info with bytearray raw_value should round-trip via dict payloads."""
    original = Info.from_bytearray(bytearray([0xAA, 0xBB]),
                                   InfoSize(2, 0),
                                   scale=2.0)

    restored = Info.from_dict(original.to_dict())

    assert restored == original
    assert isinstance(restored.raw_value, bytearray)


def test_info_serialize_deserialize_roundtrip_with_bytearray_raw_value():
    """Info bytearray payload should round-trip via serialize/deserialize."""
    original = Info.from_bytearray(bytearray([0xAA, 0xBB]),
                                   InfoSize(2, 0),
                                   scale=2.0)

    serialized = original.serialize()
    payload = json.loads(serialized)
    restored = Info.deserialize(serialized)

    assert payload["__type__"] == "Info"
    assert restored == original
    assert isinstance(restored.raw_value, bytearray)


def test_info_from_json_rejects_dict_payload():
    """Info.from_json should reject dict payloads."""
    payload = {
        "__type__": "Info",
        "raw_value": {
            "type": "int",
            "value": 15
        },
        "info_size": {
            "byte": 0,
            "bit": 4
        },
        "scale": 1.0,
    }

    with pytest.raises(TypeError):
        _ = Info.from_json(payload)


def test_infosize_from_json_rejects_dict_payload():
    """InfoSize.from_json should reject dict payloads."""
    payload = {"__type__": "InfoSize", "byte": 2, "bit": 1}

    with pytest.raises(TypeError):
        _ = InfoSize.from_json(payload)


def test_info_json_payload_shape():
    """Info.to_json should include raw type and nested info_size fields."""
    info = Info.from_unsigned_int(3, InfoSize(0, 3), scale=0.25)
    payload = json.loads(info.to_json())

    assert payload["__type__"] == "Info"
    assert payload["raw_value"]["type"] == "int"
    assert payload["raw_value"]["value"] == 3
    assert payload["info_size"] == {"byte": 0, "bit": 3}
    assert payload["scale"] == 0.25


def test_info_ordering_uses_raw_value_consistent_with_eq():
    from sltcore import Info, InfoSize
    size = InfoSize(1, 0)
    assert Info(bytearray(b"\x05"), size) == Info(bytearray(b"\x05"), size)
    assert Info(bytearray(b"\x02"), size) < Info(5, size)
    assert not Info(5, size) < Info(bytearray(b"\x05"), size)


def test_float_to_bits_half_fallback_matches_struct():
    import math
    import struct
    from sltcore.types import _float_to_bits_half
    values = [0.0, -0.0, 1.0, -2.5, 0.1, 65504.0, 65520.0, 1e6, -1e6,
              2**-14, 2**-24, 2**-25, 3 * 2**-25, 1.0009765625 + 2**-12,
              float("inf"), float("-inf")]
    for value in values:
        try:
            expected = struct.unpack(">H", struct.pack(">e", value))[0]
        except OverflowError:
            expected = 0x7C00 if value > 0 else 0xFC00
        assert _float_to_bits_half(value) == expected, value
    assert math.isnan(struct.unpack(">e", struct.pack(
        ">H", _float_to_bits_half(float("nan"))))[0])
