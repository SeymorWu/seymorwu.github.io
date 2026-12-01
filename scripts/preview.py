#!/usr/bin/env python3
"""本地预览：构建站点并启动静态服务器，可选监听文件变化自动重建。

用法：
    python scripts/preview.py                  # 构建 + 启动 http://localhost:8000
    python scripts/preview.py --watch          # 额外监听 content/ templates/ config/ css/ js/ assets/
    python scripts/preview.py --watch --interval 0.5
    python scripts/preview.py --port 8080
    python scripts/preview.py --no-build       # 直接预览现有 dist/
    python scripts/preview.py --include-drafts # 连同草稿一起构建

按 Ctrl+C 停止。仅用于本地预览，不参与发布流程。
"""

from __future__ import annotations

import argparse
import functools
import http.server
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

# 监听范围：只有这些目录里的改动会触发重建
WATCH_PATHS = ("content", "templates", "config", "css", "js", "assets")
IGNORED_PARTS = {"dist", ".git", "__pycache__", "node_modules", ".venv", "venv"}


def build(include_drafts: bool) -> int:
    command = [sys.executable, str(ROOT / "scripts" / "build.py")]
    if include_drafts:
        command.append("--include-drafts")
    return subprocess.call(command, cwd=ROOT)


def snapshot() -> dict[str, tuple[int, int]]:
    """记录被监听文件的 (mtime, size)，用于判断是否有改动。"""
    state: dict[str, tuple[int, int]] = {}
    for name in WATCH_PATHS:
        base = ROOT / name
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if any(part in IGNORED_PARTS for part in path.parts):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            state[str(path)] = (stat.st_mtime_ns, stat.st_size)
    return state


def watch_loop(interval: float, include_drafts: bool) -> None:
    state = snapshot()
    while True:
        time.sleep(interval)
        fresh = snapshot()
        if fresh == state:
            continue

        changed = [
            Path(path).relative_to(ROOT).as_posix()
            for path in sorted(set(fresh) | set(state))
            if fresh.get(path) != state.get(path)
        ]
        time.sleep(0.25)          # 防抖：编辑器可能连续写多次
        state = snapshot()

        stamp = time.strftime("%H:%M:%S")
        preview = "、".join(changed[:4]) + (f" 等 {len(changed)} 项" if len(changed) > 4 else "")
        print(f"\n[{stamp}] 检测到改动：{preview}，开始重建…", flush=True)

        code = build(include_drafts)
        if code == 0:
            print(f"[{time.strftime('%H:%M:%S')}] 重建完成，刷新浏览器查看。\n", flush=True)
        else:
            print(f"[{time.strftime('%H:%M:%S')}] 构建失败，继续使用上一次成功的产物。\n", flush=True)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        sys.stderr.write(f"  {self.address_string()} {format % args}\n")


def serve(port: int, watch: bool, interval: float, include_drafts: bool) -> None:
    if not DIST.exists():
        sys.exit("dist/ 不存在，请先执行 python scripts/build.py")

    handler = functools.partial(QuietHandler, directory=str(DIST))
    server_class = http.server.ThreadingHTTPServer
    server_class.allow_reuse_address = True
    server_class.daemon_threads = True

    if watch:
        thread = threading.Thread(
            target=watch_loop, args=(interval, include_drafts), daemon=True
        )
        thread.start()

    try:
        with server_class(("127.0.0.1", port), handler) as httpd:
            print(f"\n本地预览：http://localhost:{port}/", flush=True)
            print("文章示例：http://localhost:%d/pages/articles/sample-article.html" % port)
            if watch:
                print(
                    "监听中：content/ templates/ config/ css/ js/ assets/"
                    f"（每 {interval:g}s 检查，保存即重建）"
                )
            print("按 Ctrl+C 停止。\n")
            httpd.serve_forever()
    except OSError as error:
        sys.exit(f"端口 {port} 无法使用：{error}（可用 --port 换一个）")
    except KeyboardInterrupt:
        print("\n已停止预览。")


def main() -> int:
    parser = argparse.ArgumentParser(description="构建并预览个人网站")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-build", action="store_true", help="跳过构建，直接预览现有 dist/")
    parser.add_argument("--include-drafts", action="store_true", help="连同草稿一起构建预览")
    parser.add_argument("--watch", action="store_true", help="监听源文件变化并自动重建")
    parser.add_argument("--interval", type=float, default=1.0, help="监听检查间隔（秒），默认 1.0")
    args = parser.parse_args()

    if args.watch and args.no_build:
        sys.exit("--watch 需要构建，不能与 --no-build 同时使用。")
    if args.interval <= 0:
        sys.exit("--interval 必须大于 0。")

    if not args.no_build:
        code = build(args.include_drafts)
        if code != 0:
            sys.exit("构建失败，已停止预览。")

    serve(args.port, args.watch, args.interval, args.include_drafts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
