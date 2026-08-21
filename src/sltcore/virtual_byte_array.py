"""Zero-copy virtual byte array implementation."""
from __future__ import annotations

import operator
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
        for chunk_index, end in enumerate(self._ends):
            if index < end:
                return chunk_index
        raise IndexError("VirtualByteArray index out of range")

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

        position = 0
        for chunk in self._chunks:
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
        return b"".join(self._chunks)

    def to_bytearray(self) -> bytearray:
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
