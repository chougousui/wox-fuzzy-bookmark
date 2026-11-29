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
    uv pip install --offline --target {{dist_dir}} --no-deps purefzf
    rm -rf {{dist_dir}}/*.dist-info {{dist_dir}}/__pycache__ {{dist_dir}}/purefzf/__pycache__ {{dist_dir}}/.lock {{dist_dir}}/bin
    cd {{dist_dir}} && uv run --project {{justfile_directory()}} python -m zipfile -c {{justfile_directory()}}/{{wox_package}} *

# 依次执行规范检查, 类型检查, 格式化, 单元测试与构建
all: lint typecheck fmt test build

# 清理构建产物与缓存
clean:
    rm -rf dist .pytest_cache .ruff_cache
