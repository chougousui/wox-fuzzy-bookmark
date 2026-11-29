"""purefzf 模糊匹配模块单元测试."""

from collect_bookmarks import Bookmark
from fuzzy_match import match_bookmarks


def test_limit_and_empty_query() -> None:
    """验证 limit 截断生效."""
    bookmarks = [Bookmark(title=f"Item {i}", url=f"https://item{i}.test") for i in range(25)]
    assert len(match_bookmarks("", bookmarks, limit=10)) == 10
    assert len(match_bookmarks("item", bookmarks, limit=5)) == 5
    assert match_bookmarks("item", bookmarks, limit=0) == []


def test_default_requires_contiguous_substring() -> None:
    """默认必须匹配连续子串, 不会把分散字符当作命中."""
    bookmarks = [
        Bookmark(title="Gmail", url="https://mail.google.com"),
        Bookmark(title="Fake", url="https://example.com/g11m22a33i44l"),
        Bookmark(title="Work Gmail", url="https://mail.google.com/u/1"),
    ]

    matches = match_bookmarks("gmail", bookmarks)
    assert [match.title for match in matches] == ["Gmail", "Work Gmail"]


def test_smart_case_and_no_accent_normalization() -> None:
    """验证 Smart Case 且明确不做重音字母归一化."""
    bookmarks = [
        Bookmark(title="FastAPI Docs", url="https://fastapi.tiangolo.com"),
        Bookmark(title="fastapi mirror", url="https://mirror.example.com"),
        Bookmark(title="Café Menu", url="https://cafe.example.com"),
    ]

    # 全小写不区分大小写
    lowercase_matches = match_bookmarks("fastapi", bookmarks)
    assert len(lowercase_matches) == 2

    # 含大写时区分大小写
    uppercase_matches = match_bookmarks("FastAPI", bookmarks)
    assert [match.title for match in uppercase_matches] == ["FastAPI Docs"]

    # 不做重音归一化: e 不应匹配仅含 é 的标题/网址
    accent_only = [Bookmark(title="Café", url="https://bar.org")]
    assert match_bookmarks("cafe", accent_only) == []
    assert [match.title for match in match_bookmarks("café", accent_only)] == ["Café"]


def test_title_and_url_concatenation_behavior() -> None:
    """标题非空时按 '标题 网址' 串联匹配, 标题为空时整行仅包含网址."""
    bookmarks = [
        Bookmark(title="GitHub", url="https://github.com"),
        Bookmark(title="", url="https://example.com"),
    ]

    titled_matches = match_bookmarks("^GitHub https://github.com$", bookmarks)
    assert [match.url for match in titled_matches] == ["https://github.com"]

    untitled_matches = match_bookmarks("^https://example.com$", bookmarks)
    assert [match.url for match in untitled_matches] == ["https://example.com"]


def test_multi_word_unordered_across_title_and_url() -> None:
    """支持空格分词乱序全匹配, 同时覆盖标题和网址."""
    bookmarks = [
        Bookmark(title="Python Packaging Guide", url="https://packaging.python.org"),
        Bookmark(title="Wox Launcher", url="https://github.com/Wox-launcher/Wox"),
        Bookmark(title="", url="https://docs.rs/purefzf"),
    ]

    # 乱序且跨标题与 URL
    matches = match_bookmarks("github wox", bookmarks)
    assert [match.title for match in matches] == ["Wox Launcher"]

    # 空标题书签依然可通过 URL 命中
    untitled_matches = match_bookmarks("purefzf docs", bookmarks)
    assert [match.url for match in untitled_matches] == ["https://docs.rs/purefzf"]


def test_fzf_extended_syntax() -> None:
    """验证 '反向模糊匹配, ^行首, 行尾$, !排除 等 fzf 扩展语法."""
    bookmarks = [
        Bookmark(title="Alpha Docs", url="https://docs.alpha.dev/guide"),
        Bookmark(title="Alpha Blog", url="https://blog.alpha.dev/post"),
        Bookmark(title="Beta Docs", url="https://docs.beta.dev/guide"),
        Bookmark(title="Scattered", url="https://example.com/g11m22a33i44l"),
    ]

    # 在 fuzzy=False 模式下, ' 反向切回模糊匹配
    fuzzy_matches = match_bookmarks("'gmail", bookmarks)
    assert [match.title for match in fuzzy_matches] == ["Scattered"]

    # ^ 整行开头
    prefix_matches = match_bookmarks("^beta", bookmarks)
    assert [match.title for match in prefix_matches] == ["Beta Docs"]

    # $ 整行结尾
    suffix_matches = match_bookmarks("post$", bookmarks)
    assert [match.title for match in suffix_matches] == ["Alpha Blog"]

    # ! 排除词
    excluded_matches = match_bookmarks("alpha !blog", bookmarks)
    assert [match.title for match in excluded_matches] == ["Alpha Docs"]
