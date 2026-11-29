"""unique_everseen 去重原语单元测试."""

from itertools import islice
from operator import attrgetter

from collect_bookmarks import Bookmark
from unique_everseen import unique_everseen


def test_preserves_order_and_handles_edge_inputs() -> None:
    """不传 key 时保序去重, 正确处理空输入, 全重复与假值元素."""
    assert list(unique_everseen([])) == []
    assert list(unique_everseen(["only"])) == ["only"]
    assert list(unique_everseen(["x", "x", "x"])) == ["x"]
    assert list(unique_everseen(["a", "b", "a", "c", "b"])) == ["a", "b", "c"]
    assert list(unique_everseen([None, "", None, "", "ok"])) == [None, "", "ok"]


def test_deduplicate_objects_by_key_preserves_first_record() -> None:
    """核心场景: 按属性或键去重时保留首次出现的完整记录, 支持不可哈希对象."""
    bookmarks = [
        Bookmark(title="First GitHub", url="https://github.com"),
        Bookmark(title="", url="https://example.com"),
        Bookmark(title="Duplicate GitHub", url="https://github.com"),
        Bookmark(title="Later Example Title", url="https://example.com"),
        Bookmark(title="Python", url="https://python.org"),
    ]
    assert list(unique_everseen(bookmarks, key=attrgetter("url"))) == [
        Bookmark(title="First GitHub", url="https://github.com"),
        Bookmark(title="", url="https://example.com"),
        Bookmark(title="Python", url="https://python.org"),
    ]

    # 不可哈希元素 (dict) 配合 key 去重
    records = [
        {"id": 1, "name": "first"},
        {"id": 2, "name": "second"},
        {"id": 1, "name": "duplicate"},
    ]
    assert list(unique_everseen(records, key=lambda item: item["id"])) == [
        {"id": 1, "name": "first"},
        {"id": 2, "name": "second"},
    ]


def test_lazy_iteration_and_single_key_call() -> None:
    """验证惰性按需消费迭代器, 且每个已消费元素仅调用一次 key."""
    consumed: list[str] = []
    key_calls: list[str] = []

    def source():
        for value in ["A", "a", "B", "b", "C", "D"]:
            consumed.append(value)
            yield value

    def normalize(value: str) -> str:
        key_calls.append(value)
        return value.lower()

    iterator = unique_everseen(source(), key=normalize)
    assert consumed == []
    assert list(islice(iterator, 3)) == ["A", "B", "C"]
    assert consumed == ["A", "a", "B", "b", "C"]
    assert key_calls == ["A", "a", "B", "b", "C"]
