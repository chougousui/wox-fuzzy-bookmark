"""Wox v2 多浏览器模糊书签插件入口.

核心行为:
- 启动时 (init) 读取一次浏览器书签到内存并记录源文件 stat 指纹.
- 进入插件关键字模式 (on_enter_plugin_query) 时检查文件指纹, 仅在书签更新时重新加载.
- 用户持续输入字符 (query) 时全程在内存中匹配过滤, 不重复读取文件.
- 最多显示 10 条结果, 标题为空时留空, 副标题仅显示纯 URL, 回车用系统默认浏览器打开.
- 保留 Wox 默认使用加分 (使用 URL 作为稳定 identity_key, 并将匹配分映射到温和区间).
- 注册 search_bookmarks 插件工具供其他 Wox 插件调用.
"""

import webbrowser
from dataclasses import asdict

from wox_plugin import (
    ActionContext,
    Context,
    InvokePluginToolHandlerOption,
    InvokePluginToolHandlerResult,
    LogLevel,
    PluginInitParams,
    PluginToolAnnotations,
    PluginToolDescriptor,
    PluginToolError,
    PublicAPI,
    Query,
    RegisterPluginToolOption,
    Result,
    ResultAction,
    WoxImage,
)

from collect_bookmarks import (
    Bookmark,
    get_bookmarks_fingerprint,
    load_bookmarks,
)
from fuzzy_match import match_bookmarks

SUPPORTED_BROWSERS = ["brave", "chrome", "edge", "firefox"]
BROWSERS_SETTING_KEY = "browsers"
DEFAULT_TOOL_LIMIT = 10
MAX_TOOL_LIMIT = 50
PLUGIN_ICON = WoxImage.new_relative("icon.svg")


class FuzzyBookmarkPlugin:
    """Wox v2 多浏览器模糊书签插件主类."""

    def __init__(self) -> None:
        self._api: PublicAPI
        self._selected_browsers: list[str] = list(SUPPORTED_BROWSERS)
        self._bookmarks: list[Bookmark] = []
        self._fingerprint: str | None = None

    async def init(self, ctx: Context, init_params: PluginInitParams) -> None:
        """初始化插件: 读取浏览器来源配置, 注册生命周期钩子与工具, 并首次加载书签到内存."""
        self._api = init_params.api
        raw_browsers = await self._api.get_setting(ctx, BROWSERS_SETTING_KEY)
        self._selected_browsers = _parse_selected_browsers(raw_browsers)
        await self._api.on_setting_changed(ctx, self._on_setting_changed)
        await self._api.on_enter_plugin_query(ctx, self._refresh_if_changed)
        await self._api.register_plugin_tool(
            ctx,
            RegisterPluginToolOption(
                tool=SEARCH_BOOKMARKS_TOOL_DESCRIPTOR,
                handler=self._handle_search_bookmarks_tool,
            ),
        )
        await self._refresh_if_changed(ctx, force=True)

    async def _on_setting_changed(self, ctx: Context, key: str, value: str) -> None:
        """响应浏览器来源配置变更, 立即重新加载书签."""
        if key != BROWSERS_SETTING_KEY:
            return
        self._selected_browsers = _parse_selected_browsers(value)
        await self._refresh_if_changed(ctx, force=True)

    async def _refresh_if_changed(self, ctx: Context, *, force: bool = False) -> None:
        """对比浏览器书签文件指纹, 仅在首次或文件变化时重新读取书签."""
        current_fingerprint = get_bookmarks_fingerprint(self._selected_browsers)
        if not force and self._fingerprint is not None and current_fingerprint == self._fingerprint:
            return

        bookmarks, errors = load_bookmarks(self._selected_browsers)
        self._bookmarks = bookmarks
        self._fingerprint = current_fingerprint

        for load_error in errors:
            await self._api.log(
                ctx,
                LogLevel.ERROR,
                f"读取 {load_error.browser} 书签失败: {load_error.message}",
            )

    async def query(self, ctx: Context, query: Query) -> list[Result]:
        """响应 Wox 搜索查询, 直接在内存书签列表中匹配并返回最多 10 条结果."""
        if self._fingerprint is None:
            await self._refresh_if_changed(ctx)

        matched_bookmarks = match_bookmarks(
            query.search,
            self._bookmarks,
            limit=10,
        )
        if not matched_bookmarks:
            return []

        max_score = max(match.score for match in matched_bookmarks)
        results = [
            Result(
                title=match.title,
                sub_title=match.url,
                icon=PLUGIN_ICON,
                score=(round((match.score / max_score) * 100) if max_score > 0 and match.score > 0 else 0),
                identity_key=match.url,
                actions=[
                    ResultAction(
                        name="Open",
                        is_default=True,
                        context_data={"url": match.url},
                        action=_open_bookmark_url,
                    )
                ],
            )
            for match in matched_bookmarks
        ]

        return results

    async def _handle_search_bookmarks_tool(
        self,
        ctx: Context,
        option: InvokePluginToolHandlerOption,
    ) -> InvokePluginToolHandlerResult:
        """处理其他 Wox 插件发起的 search_bookmarks 工具调用."""
        arguments = option.arguments or {}
        query_text = arguments.get("query")
        if not isinstance(query_text, str):
            return InvokePluginToolHandlerResult(
                error=PluginToolError(
                    code="invalid_arguments",
                    message="参数 query 必须为字符串",
                )
            )

        raw_limit = arguments.get("limit", DEFAULT_TOOL_LIMIT)
        if type(raw_limit) is not int:
            return InvokePluginToolHandlerResult(
                error=PluginToolError(
                    code="invalid_arguments",
                    message="参数 limit 必须为整数",
                )
            )
        limit = max(1, min(raw_limit, MAX_TOOL_LIMIT))

        await self._refresh_if_changed(ctx)
        matched_bookmarks = match_bookmarks(query_text, self._bookmarks, limit=limit)
        return InvokePluginToolHandlerResult(output={"bookmarks": [asdict(match) for match in matched_bookmarks]})


def _parse_selected_browsers(raw_value: str) -> list[str]:
    """解析 Wox 逗号分隔的多选浏览器配置."""
    selected = set(raw_value.split(","))
    if "all" in selected:
        return list(SUPPORTED_BROWSERS)
    return [browser for browser in SUPPORTED_BROWSERS if browser in selected]


async def _open_bookmark_url(_ctx: Context, action_context: ActionContext) -> None:
    """使用系统默认浏览器打开书签网址."""
    url = action_context.context_data.get("url")
    if not url:
        return
    webbrowser.open(url)


SEARCH_BOOKMARKS_TOOL_DESCRIPTOR = PluginToolDescriptor(
    name="search_bookmarks",
    description="搜索 Brave/Chrome/Edge/Firefox 默认书签, 支持类 fzf 模糊匹配.",
    input_schema={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "搜索文字, 支持 fzf 扩展语法",
            },
            "limit": {
                "type": "integer",
                "description": f"返回条数, 默认 {DEFAULT_TOOL_LIMIT}, 最大 {MAX_TOOL_LIMIT}",
                "minimum": 1,
                "maximum": MAX_TOOL_LIMIT,
                "default": DEFAULT_TOOL_LIMIT,
            },
        },
        "required": ["query"],
    },
    output_schema={
        "type": "object",
        "properties": {
            "bookmarks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "url": {"type": "string"},
                        "score": {"type": "integer"},
                    },
                    "required": ["title", "url", "score"],
                },
            }
        },
        "required": ["bookmarks"],
    },
    annotations=PluginToolAnnotations(
        read_only=True,
        destructive=False,
        idempotent=True,
        requires_ui=False,
    ),
)

plugin = FuzzyBookmarkPlugin()
