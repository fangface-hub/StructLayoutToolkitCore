"""Zero-copy virtual byte array implementation."""
from __future__ import annotations

import operator
from bisect import bisect_right
from collections.abc import Iterable, Iterator


class virtual_bytearray:  # pylint: disable=invalid-name
    """A byte sequence composed of multiple non-owning buffer views."""

    def __init__(
            self,
            chunks: Iterable[bytes | bytearray | virtual_bytearray] = (),
    ):
        self._chunks: list[memoryview] = []
        self._ends: list[int] = []
        length = 0

        for chunk in chunks:
            if isinstance(chunk, virtual_bytearray):
                views = chunk._chunks
            elif isinstance(chunk, (bytes, bytearray)):
                views = (memoryview(chunk).cast("B"), )
            else:
                raise TypeError("chunks must contain only bytes, bytearray, or "
                                "VirtualByteArray instances")

            for view in views:
                if not view:
                    continue
                self._chunks.append(view)
                length += len(view)
                self._ends.append(length)

        self._length = length

    def __len__(self) -> int:
        return self._length

    def __getitem__(self, key: int | slice) -> int | "virtual_bytearray":
        """Return a byte or a slice.

        Slices with step 1 are zero-copy views of the underlying buffers.
        Slices with any other step return a new copy that does not share
        memory with the original, so writes to it are not reflected.
        """
        if isinstance(key, slice):
            start, stop, step = key.indices(self._length)
            if step != 1:
                return virtual_bytearray([self.to_bytes()[key]])
            return self._slice(start, stop)

        try:
            index = operator.index(key)
        except TypeError as error:
            raise TypeError(
                "VirtualByteArray indices must be integers or slices"
            ) from error

        if index < 0:
            index += self._length
        if index < 0 or index >= self._length:
            raise IndexError("VirtualByteArray index out of range")

        chunk_index = self._find_chunk(index)
        chunk_start = 0 if chunk_index == 0 else self._ends[chunk_index - 1]
        return self._chunks[chunk_index][index - chunk_start]

    def _find_chunk(self, index: int) -> int:
        chunk_index = bisect_right(self._ends, index)
        if chunk_index >= len(self._ends):
            raise IndexError("VirtualByteArray index out of range")
        return chunk_index

    def write_byte(self, index: int, value: int) -> None:
        """Write one byte to the underlying mutable chunk."""
        try:
            index = operator.index(index)
            value = operator.index(value)
        except TypeError as error:
            raise TypeError("index and value must be integers") from error

        if index < 0:
            index += self._length
        if index < 0 or index >= self._length:
            raise IndexError("VirtualByteArray index out of range")
        if value < 0 or value > 255:
            raise ValueError("byte must be in range(0, 256)")

        chunk_index = self._find_chunk(index)
        chunk_start = 0 if chunk_index == 0 else self._ends[chunk_index - 1]
        chunk = self._chunks[chunk_index]
        if chunk.readonly:
            raise TypeError("cannot write to an immutable chunk")
        chunk[index - chunk_start] = value

    def write_slice(
        self,
        start: int,
        data: bytes | bytearray | "virtual_bytearray",
    ) -> None:
        """Write bytes across the underlying chunks without resizing.

        No intermediate copy is made for bytes/bytearray sources, so the
        behavior is undefined if `data` overlaps the destination memory.
        """
        try:
            start = operator.index(start)
        except TypeError as error:
            raise TypeError("start must be an integer") from error

        if not isinstance(data, (bytes, bytearray, virtual_bytearray)):
            raise TypeError(
                "data must be bytes, bytearray, or VirtualByteArray")

        data_length = len(data)
        range_invalid = (start < 0 or start > self._length
                         or data_length > self._length - start)
        if range_invalid:
            raise IndexError("VirtualByteArray slice out of range")
        if data_length == 0:
            return

        end = start + data_length
        chunk_index = self._find_chunk(start)
        target_chunks: list[tuple[memoryview, int, int]] = []
        chunk_start = 0 if chunk_index == 0 else self._ends[chunk_index - 1]
        while chunk_start < end:
            chunk = self._chunks[chunk_index]
            local_start = max(start, chunk_start) - chunk_start
            local_end = min(end, chunk_start + len(chunk)) - chunk_start
            target_chunks.append((chunk, local_start, local_end))
            if chunk.readonly:
                raise TypeError("cannot write to an immutable chunk")
            chunk_index += 1
            chunk_start += len(chunk)

        source = data
        if isinstance(data, virtual_bytearray):
            source = data.to_bytes()
        position = 0
        for chunk, local_start, local_end in target_chunks:
            size = local_end - local_start
            chunk[local_start:local_end] = source[position:position + size]
            position += size

    @classmethod
    def _from_views(cls, chunks: list[memoryview]) -> "virtual_bytearray":
        result = cls()
        result._chunks = chunks
        length = 0
        for chunk in chunks:
            length += len(chunk)
            result._ends.append(length)
        result._length = length
        return result

    def _slice(self, start: int, stop: int) -> "virtual_bytearray":
        if start >= stop:
            return virtual_bytearray()

        chunks: list[memoryview] = []

        first = bisect_right(self._ends, start)
        position = 0 if first == 0 else self._ends[first - 1]
        for chunk in self._chunks[first:]:
            chunk_end = position + len(chunk)
            overlap_start = max(start, position)
            overlap_end = min(stop, chunk_end)
            if overlap_start < overlap_end:
                chunks.append(chunk[overlap_start - position:overlap_end -
                                    position])
            if chunk_end >= stop:
                break
            position = chunk_end

        return type(self)._from_views(chunks)

    def __iter__(self) -> Iterator[int]:
        for chunk in self._chunks:
            yield from chunk

    def to_bytes(self) -> bytes:
        """Convert the virtual_bytearray to a bytes object."""
        return b"".join(self._chunks)

    def to_bytearray(self) -> bytearray:
        """Convert the virtual_bytearray to a bytearray object."""
        result = bytearray(self._length)
        destination = memoryview(result)
        offset = 0
        for chunk in self._chunks:
            end = offset + len(chunk)
            destination[offset:end] = chunk
            offset = end
        return result

    def __repr__(self) -> str:
        return (f"{type(self).__name__}(length={self._length}, "
                f"chunks={len(self._chunks)})")
