"""Wox 插件纯函数逻辑单元测试."""

from wox_fuzzy_bookmark import _parse_selected_browsers


def test_parse_selected_browsers() -> None:
    """验证浏览器来源配置字符串解析规则."""
    assert _parse_selected_browsers("all") == ["brave", "chrome", "edge", "firefox"]
    assert _parse_selected_browsers("firefox,brave") == ["brave", "firefox"]
    assert _parse_selected_browsers("") == []
