# wox-fuzzy-bookmark

Wox v2 多浏览器类 fzf 模糊书签搜索插件.

## 开发出发点

- Wox 官方自带的书签搜索功能不对外暴露搜索能力以供其他扩展功能使用, 颇为不便.
- 默认搜索不支持将书签的标题 (`title`) 与网址 (`url`) 组合在一起搜索; 现实中部分书签自定义了标题而部分没有, 用户往往只记得零星的关键词, 有必要将标题与网址结合起来供用户统一搜索.

## 功能

- 支持 Brave, Chrome, Edge, Firefox 默认 Profile 书签读取 (不读取 `AccountBookmarks`, 同 URL 按此顺序保留首条)
- 启动时预加载书签到内存, 进入关键字模式时通过轻量文件指纹检测更新, 输入字符时全程纯内存过滤
- 基于 `purefzf` 的多词乱序模糊匹配, 串联标题与网址一起匹配, 支持 fzf 扩展语法 (`'词`, `^词`, `词$`, `!词`) 与 Smart Case
- 回车使用系统默认浏览器打开, 保留 Wox 默认使用加分
- 注册 `search_bookmarks` 插件工具供其他 Wox 插件调用

## 使用注意

- 本插件默认触发词为 `b`. 使用前, 对 Wox 自带的原生浏览器书签插件, 不仅要禁用, 还需要删除其 `b` 触发词绑定.

## 开发与构建

```bash
just sync       # 同步 uv 虚拟环境
just lint       # 代码规范检查与自动修复
just typecheck  # 静态类型检查与自动修复 (uv check / ty)
just fmt        # 代码格式化
just test       # 运行单元测试
just build      # 打包干净的插件目录与 .wox 包 (不含 wox-plugin 与测试文件)
just all        # 依次执行 lint, typecheck, fmt, test, build
just clean      # 清理构建产物与缓存 (dist, .pytest_cache, .ruff_cache)
```
