"""基于 purefzf 的书签匹配模块.

将每条书签的标题和网址串联为单行进行匹配:
- 标题非空时合成 "{title} {url}", 标题为空时仅使用 "{url}".
- 默认启用连续子串精确匹配 (fuzzy=False), 并启用 Smart Case.
- 保留 fzf 扩展语法 (多词乱序全匹配, '模糊匹配, ^行首, 行尾$, !排除).
- 不做重音归一化 (normalize=False).
"""

from dataclasses import dataclass

import purefzf

from collect_bookmarks import Bookmark


@dataclass(frozen=True, slots=True)
class MatchedBookmark(Bookmark):
    """匹配命中的书签及其 purefzf 分值."""

    score: int


def match_bookmarks(
    query: str,
    bookmarks: list[Bookmark],
    *,
    limit: int = 10,
) -> list[MatchedBookmark]:
    """使用 purefzf 对书签列表进行过滤与排序.

    Args:
        query: 用户输入的查询字符串.
        bookmarks: 候选书签列表.
        limit: 最多返回的结果数量.

    Returns:
        按匹配程度从高到低排列的 MatchedBookmark 列表.
    """
    if limit <= 0 or not bookmarks:
        return []

    candidate_lines = [
        f"{bookmark.title} {bookmark.url}" if bookmark.title else bookmark.url
        for bookmark in bookmarks
    ]  # fmt: skip

    fzf_matches = purefzf.matches(
        query,
        candidate_lines,
        fuzzy=False,
        extended=True,
        case="smart",
        normalize=False,
        sort=True,
    )

    return [
        MatchedBookmark(
            title=bookmarks[match.index].title,
            url=bookmarks[match.index].url,
            score=match.score,
        )
        for match in fzf_matches[:limit]
    ]
