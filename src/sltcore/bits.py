"""Bit-level operations for structured data layouts."""
from sltcore.types import Info, InfoSize
from sltcore.virtual_byte_array import virtual_bytearray


def _int_from_bytes(buf: bytearray | virtual_bytearray) -> int:
    """Convert a byte sequence to an integer without materializing it."""
    if isinstance(buf, virtual_bytearray):
        buf = buf.to_bytes()
    return int.from_bytes(buf, "big")


def bits_get(buf: bytearray | virtual_bytearray,
             offset: InfoSize,
             size: InfoSize,
             scale: float = 1.0) -> Info:
    """Extract a slice of bits from a bytearray or virtual_bytearray.

    The returned Info contains the extracted value and its size. The
    ``scale`` parameter represents the LSB weight used for value
    normalization.

    Args:
        buf: The source bytearray or virtual_bytearray.
        offset: The bit offset from the start of ``buf``.
        size: The number of bits to extract.
        scale: The LSB weight used for value normalization.

    Returns:
        An Info containing the extracted value and its size.

    Raises:
        IndexError: If the requested range exceeds the buffer length.

    Notes:
        Byte-aligned results are zero-copy views, so later changes to ``buf``
        are visible through the returned Info. Other ranges are front-packed
        into the raw value, with the first bit aligned to its most significant
        bit. Only the necessary byte range is extracted.
    """
    _check_range(len(buf), offset, size)
    if offset.bit == 0 and size.bit == 0:
        raw_value = virtual_bytearray([buf
                                       ])[offset.byte:offset.byte + size.byte]
        return Info(raw_value=raw_value, info_size=size, scale=scale)

    # Correct byte span (handles cross-byte bit ranges)
    need = _required_bytes_for_extraction(offset, size)

    # Extract bytes
    chunk = virtual_bytearray([buf])[offset.byte:offset.byte + need]
    value = _int_from_bytes(chunk)

    # Front-pack
    shift = (need * 8) - size.bits - offset.bit
    value >>= shift

    # Mask to exact bit length
    value &= (1 << size.bits) - 1

    return Info(raw_value=value, info_size=size, scale=scale)


def bits_set(buf: bytearray, offset: InfoSize, value: Info) -> None:
    """
    Set a bit slice in `buf` starting at `offset`.
    `value.info_size` defines the target width and `value` provides
    the raw data to be written.
    """
    write_size = value.info_size
    _check_range(len(buf), offset, write_size)

    if isinstance(value.raw_value, (bytearray, virtual_bytearray)):
        if offset.bit == 0 and write_size.bit == 0:
            source = virtual_bytearray([value.raw_value])[:write_size.byte]
            buf[offset.byte:offset.byte +
                write_size.byte] = (source.to_bytearray())
            return
        raw_value = (_int_from_bytes(value.raw_value[:write_size.bytes])
                     & write_size.mask)
    else:
        raw_value = value.to_unsigned_int & write_size.mask

    # Correct byte span
    need = _required_bytes_for_extraction(offset, write_size)

    start = offset.byte
    end = start + need

    # Read existing bytes
    chunk = _int_from_bytes(virtual_bytearray([buf])[start:end])

    # Compute shift
    shift = (need * 8) - write_size.bits - offset.bit

    # Build mask
    mask = ((1 << write_size.bits) - 1) << shift

    # Clear target field and insert new value
    chunk = (chunk & ~mask) | ((raw_value << shift) & mask)

    # Write back
    buf[start:end] = chunk.to_bytes(need, "big")


def _check_range(buf_len: int, offset: InfoSize, size: InfoSize) -> None:
    """Raise IndexError if the bit range exceeds the buffer length."""
    if offset.bits + size.bits > buf_len * 8:
        raise IndexError("bit range exceeds buffer length")


def _required_bytes_for_extraction(offset: InfoSize, size: InfoSize) -> int:
    """
    Calculates the number of bytes required to extract a bit slice
    starting at the given offset and spanning the given size.

    Parameters:
    - offset (InfoSize): The bit offset from the start of the buffer.
    - size (InfoSize): The number of bits to extract.

    Returns:
    - int: The number of bytes required to extract the specified bit slice.
    """
    return (offset.bit + size.bits + 7) >> 3
