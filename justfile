dist_dir := "dist/wox-fuzzy-bookmark"
wox_package := "dist/wox-fuzzy-bookmark.wox"

# 列出所有可用命令
default:
    @just --list

# 同步 uv 虚拟环境
sync:
    uv sync

# 代码规范检查与自动修复
lint:
    uv run ruff check --fix .

# 静态类型检查与自动修复
typecheck:
    uv check --preview-features check-command --fix

# 代码格式化
fmt:
    uv run ruff format .

# 运行单元测试
test:
    uv run pytest

# 打包干净的插件目录与 .wox 包
build:
    rm -rf dist
    mkdir -p {{dist_dir}}
    cp src/plugin.json src/icon.svg src/*.py {{dist_dir}}/
    uv run python -c 'import pathlib, purefzf, shutil; shutil.copytree(pathlib.Path(purefzf.__file__).parent, pathlib.Path("{{dist_dir}}/purefzf"), ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))'
    uv run python -c 'import pathlib, shutil; shutil.make_archive("{{dist_dir}}", "zip", "{{dist_dir}}"); pathlib.Path("{{dist_dir}}.zip").replace("{{wox_package}}")'

# 依次执行规范检查, 类型检查, 格式化, 单元测试与构建
all: lint typecheck fmt test build

# 清理构建产物与缓存
clean:
    rm -rf dist .pytest_cache .ruff_cache
