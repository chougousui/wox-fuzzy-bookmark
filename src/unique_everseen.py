"""按首次出现顺序去重的通用迭代器原语 (源自 Python 官方 itertools 配方)."""

from collections.abc import Callable, Hashable, Iterable, Iterator
from typing import cast


def unique_everseen[T, K: Hashable](
    iterable: Iterable[T],
    key: Callable[[T], K] | None = None,
) -> Iterator[T]:
    """遍历可迭代对象并按首次出现顺序去重, 可通过 key 指定去重依据."""
    seen: set[Hashable] = set()
    for element in iterable:
        marker = cast(Hashable, element) if key is None else key(element)
        if marker in seen:
            continue
        seen.add(marker)
        yield element
