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
    """Extracts a slice of bits from the given bytearray
       starting at the specified bit offset and spanning
       the specified bit size. Returns an Info object containing
       the extracted raw value and an InfoSize representing
       the size of the extracted data.
       the `scale` parameter represents the LSB weight used
         for value normalization.
    Parameters:
    - buf: The source bytearray or virtual_bytearray to extract bits from.
    - offset (InfoSize): The bit offset from the start of buf to begin
      extraction.
    - size (InfoSize): The number of bits to extract.
    - scale (float): The LSB weight used for value normalization.

    Returns:
    - Info: An Info object where raw_value contains the extracted bits as an
      integer, and info_size indicates the size of the extracted data.

    Raises:
    - IndexError: If the requested range exceeds the buffer length.

    Notes:
    - For byte-aligned ranges, raw_value is a zero-copy view of buf, so later
      changes to buf are visible through the returned Info.
    - The extraction returns the bits as an integer in the raw_value
      field of the Info object.
    - Only the necessary byte range is extracted.
    - Leading and trailing unwanted bits are masked out.
    - The returned Info object's raw_value is front-packed, meaning
      the first bit of the extracted range aligns with the most
      significant bit of raw_value.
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
