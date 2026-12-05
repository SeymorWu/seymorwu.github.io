#!/usr/bin/env python3
"""Markdown → 文章源文件转换器（零第三方依赖）。

产物格式与 content/articles/_template.html 完全一致：
    ---
    title: ...
    ...
    ---

    <p>语义 HTML 片段</p>

因此可以直接被 scripts/build.py 消费，再生成 dist/ 下的正式文章页。

设计约束（见 AGENTS.md / docs/DESIGN.md 第六节）：
1. 不引入 markdown / markdown2 / mistune 等依赖，只用标准库；requirements.txt 不变。
2. 不生成完整页面：文章头（title / 日期 / 分类 / 阅读时长）由 templates/article.html
   负责，本脚本只产出 front matter + 正文片段。
3. 正文资源路径写「站点根相对路径」（assets/images/x.png），由 build.py 补 ../../ 前缀。
4. 仅使用阅读器已支持的语义标签与 class：h1/h2/h3/p/blockquote/figure/table/pre/code/
   ul/ol/hr/sup.footnote-ref/.article__notes/.article__note/.table-wrap。

标题约定：标准 Markdown 映射——# → <h1>、## → <h2>、### → <h3>（上限 h6）。
文章主标题同样由 front matter 的 title 渲染为 <h1 class="article__title">，
因此正文若用 # 写标题，页面会出现两个 h1（用户写作习惯如此，不去重）。

用法：
    python scripts/md2article.py draft.md                    # → content/articles/draft.html
    python scripts/md2article.py draft.md -o custom.html     # 指定输出文件名
    python scripts/md2article.py draft.md --stdout           # 只看结果，不写文件
    python scripts/md2article.py draft.md --check            # 只校验，不写文件
    python scripts/md2article.py a.md b.md --force           # 批量 + 覆盖
    python scripts/md2article.py draft.md --title "文章标题"  # 无 front matter 时补标题
    python scripts/md2article.py draft.md --import-images    # 转存本地图片并改写为站点路径

详细映射表见 docs/DEVELOPMENT.md「用 Markdown 写稿」一节。
"""

from __future__ import annotations

import argparse
import hashlib
import html
import re
import sys
from dataclasses import dataclass, field
from datetime import date as today_date
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "content" / "articles"

# 与 build.py 保持一致的校验常量
REQUIRED_FIELDS = ("title", "date", "category", "layout", "summary", "status")
FIELD_ORDER = (
    "title", "subtitle", "author", "date", "updated",
    "category", "layout", "summary", "status",
)
VALID_LAYOUTS = {"literary", "essay"}
VALID_STATUSES = {"published", "sample", "draft"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")

# ── 本地图片转存约束 ──────────────────────────────────────────────────────
ASSETS_REL_DIR = "assets/images"
MAX_IMAGE_BYTES = 10 * 1024 * 1024          # 单图上限 10 MB，超出拒绝转存
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".avif"}
WEB_SCHEMES = ("http://", "https://", "data:", "mailto:", "tel:", "//")
WIN_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
UNC_RE = re.compile(r"^\\\\")
SRC_WIN_ABS_RE = re.compile(r'(?:src|href)="(?:[A-Za-z]:[\\/]|\\\\)')
FENCE_ANY_RE = re.compile(r"^\s*(`{3,}|~{3,})")

# ── 块级语法 ──────────────────────────────────────────────────────────────
ATX_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
HR_RE = re.compile(r"^(?:-{3,}|\*{3,}|_{3,})\s*$")
FENCE_RE = re.compile(r"^(?P<fence>`{3,}|~{3,})\s*(?P<lang>[\w+.#-]*)\s*$")
LI_RE = re.compile(r"^(?P<indent>[ \t]*)(?P<mark>[-*+]|\d+[.)])\s+(?P<text>.*)$")
FN_DEF_RE = re.compile(r"^\[\^([^\]]+)\]:\s*(.*)$")
NOTE_OPEN_RE = re.compile(r"^:::\s*note\s*$", re.IGNORECASE)
NOTE_CLOSE_RE = re.compile(r"^:::\s*$")
CAPTION_RE = re.compile(r"^:(fig)?caption:\s*(.+)$")
# 图片 src 允许含空格（Windows 截图文件名常见，如「屏幕截图 2026-08-17 155947.png」）。
# 非贪婪匹配 src，可选尾部 "title" 由独立分组捕获，避免把 title 并进 src。
# 整行版用 .+? 配合结尾 \)\s*$ 锚定，可容纳路径中的括号；
# 行内版用 [^)]*? 防止跨越相邻图片误匹配。
IMG_RE = re.compile(r'^!\[([^\]]*)\]\((.+?)(?:\s+"([^"]*)")?\)\s*$')
IMG_INLINE_RE = re.compile(r'!\[([^\]]*)\]\(([^)]*?)(?:\s+"([^"]*)")?\)')

# ── 行内语法（顺序敏感：image 必须在 link 前，strong 必须在 em 前）────────
INLINE_RE = re.compile(
    r"(?P<escape>\\[\\`*_{}\[\]()#+\-.!>~|])"
    r"|(?P<codefence>`+)(?P<code>.+?)(?P=codefence)"
    r"|(?P<image>!\[(?P<alt>[^\]]*)\]\((?P<isrc>[^)]*?)(?:\s+\"(?P<ititle>[^\"]*)\")?\))"
    r"|(?P<link>\[(?P<ltext>[^\]]+)\]\((?P<lurl>[^\s)]+)(?:\s+\"(?P<ltitle>[^\"]*)\")?\))"
    r"|(?P<fn>\[\^(?P<fid>[^\]]+)\])"
    r"|(?P<strong>\*\*(?P<s1>.+?)\*\*|__(?P<s2>.+?)__)"
    r"|(?P<em>\*(?P<e1>.+?)\*|_(?P<e2>.+?)_)"
    r"|(?P<autolink><(?P<autourl>https?://[^>\s]+)>)"
)


# ── 渲染上下文 ────────────────────────────────────────────────────────────
@dataclass
class Context:
    """跨块共享的状态：脚注定义、引用计数、告警。"""

    footnotes: dict[str, str] = field(default_factory=dict)   # id → 原文
    footnote_order: list[str] = field(default_factory=list)   # 定义顺序
    fn_numbers: dict[str, int] = field(default_factory=dict)  # id → 显示序号
    fn_refs: dict[str, int] = field(default_factory=dict)     # id → 正文引用次数
    warnings: list[str] = field(default_factory=list)

    def add_definition(self, fid: str, content: str) -> None:
        if fid in self.footnotes:
            self.warnings.append(f"脚注 [^{fid}] 重复定义，已忽略后一处")
            return
        self.footnotes[fid] = content
        self.footnote_order.append(fid)

    def use(self, fid: str) -> int:
        """正文引用脚注，返回展示序号（按首次引用顺序编号）。"""
        if fid not in self.fn_numbers:
            self.fn_numbers[fid] = len(self.fn_numbers) + 1
        self.fn_refs[fid] = self.fn_refs.get(fid, 0) + 1
        return self.fn_numbers[fid]


def _attr(value: str) -> str:
    """属性值转义（含引号）。"""
    return html.escape(value, quote=True)


def _external(url: str) -> bool:
    return url.startswith(("http://", "https://"))


def render_inline(text: str, ctx: Context) -> str:
    """渲染行内 Markdown：粗体 / 斜体 / 行内代码 / 链接 / 图片 / 脚注 / 自动链接。"""
    out: list[str] = []
    pos = 0
    for match in INLINE_RE.finditer(text):
        # 普通文本必须转义，build.py 会把 body 以 |safe 注入模板
        out.append(html.escape(text[pos:match.start()], quote=False))
        g = match.groupdict()

        if g["escape"] is not None:
            out.append(html.escape(g["escape"][1], quote=False))

        elif g["code"] is not None:
            out.append(f"<code>{html.escape(g['code'], quote=False)}</code>")

        elif g["image"] is not None:
            isrc = g["isrc"].strip()   # 容忍路径首尾的多余空格（如 .png )）
            rel = " rel=\"noopener\"" if _external(isrc) else ""
            # 内联图片的 title 作为浏览器悬停提示；独占图片行的 title 由 render_figure 当 figcaption
            title = f' title="{_attr(g["ititle"])}"' if g["ititle"] else ""
            out.append(
                f'<img src="{_attr(isrc)}" alt="{_attr(g["alt"])}"'
                f'{title} loading="lazy"{rel}>'
            )

        elif g["link"] is not None:
            label = render_inline(g["ltext"], ctx)
            rel = " rel=\"noopener\"" if _external(g["lurl"]) else ""
            title = f' title="{_attr(g["ltitle"])}"' if g["ltitle"] else ""
            out.append(f'<a href="{_attr(g["lurl"])}"{title}{rel}>{label}</a>')

        elif g["fn"] is not None:
            no = ctx.use(g["fid"])
            # 同一脚注多次引用时，仅第一次带 id，避免重复 id
            anchor_id = f' id="ref{no}"' if ctx.fn_refs[g["fid"]] == 1 else ""
            out.append(
                f'<sup class="footnote-ref"><a href="#fn{no}"{anchor_id}>{no}</a></sup>'
            )

        elif g["strong"] is not None:
            inner = g["s1"] if g["s1"] is not None else g["s2"]
            out.append(f"<strong>{render_inline(inner, ctx)}</strong>")

        elif g["em"] is not None:
            inner = g["e1"] if g["e1"] is not None else g["e2"]
            out.append(f"<em>{render_inline(inner, ctx)}</em>")

        elif g["autolink"] is not None:
            url = html.escape(g["autourl"], quote=False)
            out.append(f'<a href="{_attr(g["autourl"])}" rel="noopener">{url}</a>')

        pos = match.end()

    out.append(html.escape(text[pos:], quote=False))
    return "".join(out)


# ── 块级辅助 ──────────────────────────────────────────────────────────────
def _indent_of(line: str) -> int:
    return len(re.match(r"^[ \t]*", line).group(0).expandtabs(4))


def _is_table_sep(line: str) -> bool:
    text = line.strip()
    if "|" not in text:
        return False
    cells = [c.strip() for c in text.strip("|").split("|")]
    return bool(cells) and all(re.match(r"^:?-{3,}:?$", c) for c in cells)


def _is_fence_close(line: str, char: str, length: int) -> bool:
    text = line.strip()
    return bool(text) and set(text) == {char} and len(text) >= length


def _next_nonblank(lines: list[str], start: int) -> int:
    """返回 start 之后首个非空行下标（允许 caption 与图片/表格之间隔空行）。"""
    i = start + 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    return i


def _is_block_start(lines: list[str], i: int) -> bool:
    """段落收集时遇到这些行即结束当前段落。"""
    raw = lines[i]
    text = raw.strip()
    if not text:
        return True
    if FN_DEF_RE.match(text) or NOTE_OPEN_RE.match(text) or FENCE_RE.match(text):
        return True
    if ATX_RE.match(text) or HR_RE.match(text) or text.startswith(">"):
        return True
    if LI_RE.match(raw) or CAPTION_RE.match(text) or IMG_RE.match(text):
        return True
    if i + 1 < len(lines) and "|" in text and _is_table_sep(lines[i + 1]):
        return True
    return False


def render_figure(src: str, alt: str, caption: str | None, ctx: Context) -> str:
    src = src.strip()   # 容忍路径首尾的多余空格
    parts = [
        f'  <img src="{_attr(src)}" alt="{_attr(alt)}" loading="lazy"'
        f'{" rel=\"noopener\"" if _external(src) else ""}>'
    ]
    if caption:
        parts.append(f"  <figcaption>{render_inline(caption, ctx)}</figcaption>")
    return "<figure>\n" + "\n".join(parts) + "\n</figure>"


def parse_list(lines: list[str], start: int, ctx: Context) -> tuple[list, int]:
    """解析列表：支持同级项与一级缩进子列表，返回 (items, 下一行下标)。"""
    first = LI_RE.match(lines[start])
    base = _indent_of(lines[start])
    ordered = not re.fullmatch(r"[-*+]", first.group("mark"))
    items: list[list] = []  # [正文, 子行列表]
    i = start
    n = len(lines)

    while i < n:
        match = LI_RE.match(lines[i])
        if not match:
            break
        indent = _indent_of(lines[i])
        if indent < base:
            break
        if indent > base:
            # 更深缩进视为上一项的子列表
            if not items:
                break
            child: list[str] = []
            while i < n:
                nested = LI_RE.match(lines[i])
                if lines[i].strip() and _indent_of(lines[i]) >= indent:
                    child.append(lines[i][indent:])
                    i += 1
                elif not lines[i].strip() and i + 1 < n and _indent_of(lines[i + 1]) >= indent:
                    i += 1
                else:
                    break
            items[-1][1].extend(child)
            continue

        text = match.group("text").strip()
        i += 1
        # 续行（比 base 深、但不是新的同级列表项）并入当前项
        while i < n and lines[i].strip() and not LI_RE.match(lines[i]):
            if _indent_of(lines[i]) <= base:
                break
            text += " " + lines[i].strip()
            i += 1
        items.append([text, []])

    tag = "ol" if ordered else "ul"
    rendered: list[str] = []
    for text, children in items:
        body = render_inline(text, ctx)
        if children:
            child_html = "\n".join(render_blocks(children, ctx))
            body += "\n" + "\n".join("  " + line for line in child_html.split("\n"))
        rendered.append(f"  <li>{body}</li>")
    return [f"<{tag}>\n" + "\n".join(rendered) + f"\n</{tag}>"], i


def parse_table(lines: list[str], start: int, ctx: Context,
                caption: str | None) -> tuple[list[str], int]:
    """解析 GFM 表格，输出 .table-wrap 包裹的语义表格。"""
    header = [c.strip() for c in lines[start].strip().strip("|").split("|")]
    i = start + 2  # 跳过表头与分隔行
    rows: list[list[str]] = []
    while i < len(lines) and lines[i].strip().startswith("|"):
        rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
        i += 1

    out = ['<div class="table-wrap">', "  <table>"]
    if caption:
        out.append(f'    <caption class="article__caption">{render_inline(caption, ctx)}</caption>')
    out.append("    <thead>")
    out.append("      <tr>" + "".join(
        f'<th scope="col">{render_inline(c, ctx)}</th>' for c in header
    ) + "</tr>")
    out.append("    </thead>")
    if rows:
        out.append("    <tbody>")
        for row in rows:
            cells = row + [""] * (len(header) - len(row))
            out.append("      <tr>" + "".join(
                f"<td>{render_inline(c, ctx)}</td>" for c in cells[:len(header)]
            ) + "</tr>")
        out.append("    </tbody>")
    out += ["  </table>", "</div>"]
    # 整体作为一个块返回，避免 join 时 element 之间插入多余空行
    return ["\n".join(out)], i


def render_footnotes(ctx: Context) -> list[str]:
    """按正文引用顺序输出文末脚注区，与 _template.html 一致。"""
    if not ctx.fn_numbers:
        return []
    ordered = sorted(ctx.fn_numbers.items(), key=lambda kv: kv[1])
    out = [
        '<div class="article__notes" role="doc-endnotes">',
        '  <h2 class="article__notes-title">脚注</h2>',
        "  <ol>",
    ]
    for fid, no in ordered:
        content = render_inline(ctx.footnotes.get(fid, "（缺少脚注定义）"), ctx)
        out.append(
            f'    <li id="fn{no}">{content}'
            f'<a href="#ref{no}" aria-label="返回正文">↩</a></li>'
        )
    out += ["  </ol>", "</div>"]
    return ["\n".join(out)]


def render_blocks(lines: list[str], ctx: Context) -> list[str]:
    """把 Markdown 行序列渲染为块级 HTML 片段列表（标题按标准 Markdown 映射）。"""
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        raw = lines[i]
        text = raw.strip()
        if not text:
            i += 1
            continue

        # 脚注定义：收集后从正文移除
        fn = FN_DEF_RE.match(text)
        if fn:
            body = fn.group(2)
            i += 1
            while i < n and lines[i].strip() and _indent_of(lines[i]) >= 4:
                body += " " + lines[i].strip()
                i += 1
            ctx.add_definition(fn.group(1), body)
            continue

        # 说明段 .article__note（项目特有 class）
        if NOTE_OPEN_RE.match(text):
            body: list[str] = []
            i += 1
            while i < n and not NOTE_CLOSE_RE.match(lines[i].strip()):
                body.append(lines[i].strip())
                i += 1
            i += 1 if i < n else 0
            out.append(f'<p class="article__note">{render_inline(" ".join(body), ctx)}</p>')
            continue

        # 围栏代码块：内容整体转义，避免被 build.py 当成标签
        fence = FENCE_RE.match(text)
        if fence:
            char = fence.group("fence")[0]
            length = len(fence.group("fence"))
            lang = fence.group("lang")
            code: list[str] = []
            i += 1
            while i < n and not _is_fence_close(lines[i], char, length):
                code.append(lines[i])
                i += 1
            i += 1 if i < n else 0
            cls = f' class="language-{_attr(lang)}"' if lang else ""
            out.append(f"<pre><code{cls}>{html.escape(chr(10).join(code), quote=False)}</code></pre>")
            continue

        # caption 行：必须紧邻图片/表格之前（中间可隔空行），否则按普通文本处理
        cap = CAPTION_RE.match(text)
        if cap:
            j = _next_nonblank(lines, i)
            if j < n:
                img = IMG_RE.match(lines[j].strip())
                if img:
                    out.append(render_figure(img.group(2), img.group(1), cap.group(2), ctx))
                    i = j + 1
                    continue
                if "|" in lines[j] and j + 1 < n and _is_table_sep(lines[j + 1]):
                    blocks, i = parse_table(lines, j, ctx, cap.group(2))
                    out.extend(blocks)
                    continue

        # 独立图片行 → figure
        img = IMG_RE.match(text)
        if img:
            out.append(render_figure(img.group(2), img.group(1), img.group(3), ctx))
            i += 1
            continue

        # ATX 标题按标准 Markdown 映射：# → <h1>、## → <h2>、### → <h3>，上限 h6。
        heading = ATX_RE.match(text)
        if heading:
            level = len(heading.group(1))
            title_text = heading.group(2).strip()
            html_level = min(level, 6)
            out.append(f"<h{html_level}>{render_inline(title_text, ctx)}</h{html_level}>")
            i += 1
            continue

        # 分隔线
        if HR_RE.match(text):
            out.append("<hr>")
            i += 1
            continue

        # 引用：去掉 > 前缀后递归解析，保留语义结构
        if text.startswith(">"):
            quoted: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quoted.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            inner = render_blocks(quoted, ctx)
            out.append("<blockquote>\n  " + "\n  ".join(inner) + "\n</blockquote>")
            continue

        # 列表
        if LI_RE.match(raw):
            blocks, i = parse_list(lines, i, ctx)
            out.extend(blocks)
            continue

        # GFM 表格
        if "|" in text and i + 1 < n and _is_table_sep(lines[i + 1]):
            blocks, i = parse_table(lines, i, ctx, None)
            out.extend(blocks)
            continue

        # 普通段落：单换行直接连接（中文习惯），空行分段
        para: list[str] = []
        while i < n and not _is_block_start(lines, i):
            para.append(lines[i].strip())
            i += 1
        # 兜底：孤立的块起始行（如不紧跟图片/表格的 caption）也必须消费，
        # 否则主循环停在原行，造成死循环。
        if not para and i < n:
            para.append(lines[i].strip())
            i += 1
        out.append(f"<p>{render_inline(''.join(para), ctx)}</p>")

    return out


# ── front matter ──────────────────────────────────────────────────────────
def split_front_matter(text: str) -> tuple[dict[str, str], str]:
    """解析与 build.py 兼容的极简 front matter（key: value，无嵌套）。"""
    text = text.lstrip("\ufeff")
    if not text.lstrip().startswith("---"):
        return {}, text
    stripped = text.lstrip()
    end = stripped.find("\n---", 3)
    if end == -1:
        raise ValueError("front matter 未闭合：缺少结束的 ---")
    head, body = stripped[3:end], stripped[end + 4:].lstrip("\n")

    meta: dict[str, str] = {}
    for line in head.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        meta[key.strip()] = value.replace("\r", " ").replace("\n", " ")
    return meta, body


def normalize_slug(name: str) -> str:
    """把文件名规范化为合法 slug：小写字母、数字、连字符。"""
    slug = name.strip().lower()
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"[^a-z0-9-]", "", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug


def assemble(meta: dict[str, str], body_html: str) -> str:
    """生成与 _template.html 同构的文章源文件。"""
    lines = ["---"]
    for key in FIELD_ORDER:
        lines.append(f"{key}: {meta.get(key, '')}".rstrip())
    lines += ["---", "", body_html.strip()]
    return "\n".join(lines) + "\n"


def validate(meta: dict[str, str], body_html: str, slug: str) -> list[str]:
    """复用 build.py 的关键校验规则，提前拦下不可发布的输出。"""
    errors: list[str] = []
    missing = [f for f in REQUIRED_FIELDS if not meta.get(f)]
    if missing:
        errors.append(f"缺少必需字段：{', '.join(missing)}")
    if meta.get("layout") and meta["layout"] not in VALID_LAYOUTS:
        errors.append("layout 只能是 literary 或 essay")
    if meta.get("status") and meta["status"] not in VALID_STATUSES:
        errors.append("status 只能是 published / sample / draft")
    if meta.get("date") and not DATE_RE.match(meta["date"]):
        errors.append("date 必须是 YYYY-MM-DD")
    if not SLUG_RE.match(slug):
        errors.append(f"slug 不合法：{slug!r}（只能用小写字母、数字与连字符）")
    if not body_html.strip():
        errors.append("正文为空")
    if "{{" in body_html or "{%" in body_html:
        errors.append("正文残留模板标记 {{ 或 {%")
    if 'href="/' in body_html or 'src="/' in body_html:
        errors.append("正文存在绝对路径引用（应用站点根相对路径，如 assets/images/x.png）")
    # 本地文件路径无法在站点上访问，必须转存或改写；file:// 会漏过 build.py 的白名单
    if 'src="file://' in body_html or 'href="file://' in body_html:
        errors.append("正文存在 file:// 本地路径，请用 --import-images 转存，或改为 assets/images/x.png")
    if SRC_WIN_ABS_RE.search(body_html):
        errors.append("正文存在 Windows 绝对路径，请用 --import-images 转存，或改为 assets/images/x.png")
    return errors


def _source_path_from_file_url(src: str, md_path: Path) -> Path | None:
    """把图片 src 解析为本地文件；外链 / 已是站点路径 / 相对页面路径返回 None。"""
    src = src.strip()   # 容忍路径首尾的多余空格（如「万恶之源.png 」）
    low = src.lower()
    if low.startswith(WEB_SCHEMES) or low.startswith(ASSETS_REL_DIR + "/"):
        return None
    if low.startswith(("./", "../")):
        # 已按 build.py 约定写成页面相对路径，不干预
        return None
    if low.startswith("file:"):
        parsed = urlparse(src)
        raw = unquote(parsed.path)
        if parsed.netloc and parsed.netloc.lower() != "localhost":
            raw = "\\\\" + parsed.netloc + raw.replace("/", "\\")
        # file:///C:/... → /C:/... → C:/...
        if len(raw) >= 3 and raw[0] == "/" and raw[2] == ":":
            raw = raw[1:]
        return Path(raw)
    raw = unquote(src)
    if WIN_ABS_RE.match(raw) or UNC_RE.match(raw):
        return Path(raw)
    path = Path(raw)
    return path if path.is_absolute() else md_path.parent / path


def import_local_images(text: str, md_path: Path, assets_dir: Path,
                        dry_run: bool = False) -> tuple[str, str]:
    """把 MD 中的本地图片转存到 assets_dir 并改写为站点根相对路径。

    两阶段执行：先扫描校验全部图片，全部通过后才写入，避免部分失败留下半截副作用。
    命名用内容 SHA-256 前 16 位，天然去重且可重复执行：目标已存在时不重写。

    Args:
        text: 原始 Markdown 文本
        md_path: 该 Markdown 文件路径（相对路径以它为基准解析）
        assets_dir: 转存目标目录（通常是 ROOT/assets/images）
        dry_run: 只校验并生成改写文本，不写任何文件

    Returns:
        (改写后的文本, 精简报告字符串)；无需转存时报告为空串

    Raises:
        ValueError: 图片不存在 / 格式不支持 / 超过体积上限时，汇总全部错误抛出
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    plan: list[tuple[int, re.Match, Path | None, str, bytes | None]] = []
    cache: dict[str, str] = {}       # 源路径 → 站点相对路径（同一图多处引用只处理一次）
    digests: dict[str, str] = {}     # 内容摘要 → 站点相对路径（不同源同内容也去重）
    errors: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not in_fence:
            opening = FENCE_ANY_RE.match(stripped)
            if opening:
                in_fence = True
                fence_char = opening.group(1)[0]
                fence_len = len(opening.group(1))
                continue
        else:
            if _is_fence_close(stripped, fence_char, fence_len):
                in_fence = False
            continue

        for match in IMG_INLINE_RE.finditer(line):
            src = match.group(2)
            source = _source_path_from_file_url(src, md_path)
            if source is None:
                continue
            key = str(source.resolve())
            if key in cache:
                plan.append((idx, match, None, cache[key], None))
                continue
            if not source.is_file():
                errors.append(f"图片不存在：{src}")
                continue
            ext = source.suffix.lower()
            if ext not in IMAGE_EXTENSIONS:
                errors.append(f"不支持的图片格式 {ext or '(无扩展名)'}：{src}")
                continue
            size = source.stat().st_size
            if size > MAX_IMAGE_BYTES:
                errors.append(f"图片超过 {MAX_IMAGE_BYTES // 1024 // 1024} MB：{src}")
                continue

            data = source.read_bytes()
            digest = hashlib.sha256(data).hexdigest()[:16]
            if digest in digests:
                cache[key] = digests[digest]
                plan.append((idx, match, None, digests[digest], None))
                continue

            name = f"img-{digest}{ext}"
            target = assets_dir / name
            rel = f"{ASSETS_REL_DIR}/{name}"
            # 同名但内容/大小不符时改用完整摘要，避免覆盖他人的文件
            if target.exists() and target.stat().st_size != len(data):
                name = f"img-{hashlib.sha256(data).hexdigest()}{ext}"
                target = assets_dir / name
                rel = f"{ASSETS_REL_DIR}/{name}"
            cache[key] = rel
            digests[digest] = rel
            plan.append((idx, match, target, rel, data))

    if errors:
        raise ValueError("；".join(dict.fromkeys(errors)))

    new_count = reuse_count = 0
    for _, _, target, _, data in plan:
        if target is None:
            continue
        if target.exists():
            reuse_count += 1
            continue
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        new_count += 1

    by_line: dict[int, list[tuple[re.Match, str]]] = {}
    for idx, match, _, rel, _ in plan:
        by_line.setdefault(idx, []).append((match, rel))
    for idx, items in by_line.items():
        line = lines[idx]
        for match, rel in sorted(items, key=lambda item: item[0].start(), reverse=True):
            alt, title = match.group(1), match.group(3)
            rebuilt = f'![{alt}]({rel})' if title is None else f'![{alt}]({rel} "{title}")'
            line = line[:match.start()] + rebuilt + line[match.end():]
        lines[idx] = line

    if dry_run:
        report = f"校验通过：{new_count + reuse_count} 张图片，其中 {new_count} 张待转存" if plan else ""
    else:
        report = f"转存 {new_count} 张，复用 {reuse_count} 张" if plan else ""
    return "\n".join(lines), report


def convert(text: str, meta_override: dict[str, str],
            filename: str) -> tuple[str, dict[str, str], Context]:
    """主转换流程：front matter → 块渲染 → 脚注 → 组装。

    标题只来自 front matter 或 --title；正文的 # 一律输出 <h2>，不再抽取或去重。
    """
    meta, body = split_front_matter(text)
    meta.update({k: v for k, v in meta_override.items() if v})

    lines = body.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    ctx = Context()
    blocks = render_blocks(lines, ctx)
    blocks.extend(render_footnotes(ctx))
    body_html = "\n\n".join(blocks) + "\n"

    # 默认值：草稿优先，避免误发布
    meta.setdefault("status", "draft")
    meta.setdefault("layout", "essay")
    meta.setdefault("date", today_date.today().isoformat())
    return assemble(meta, body_html), meta, ctx


# ── CLI ───────────────────────────────────────────────────────────────────
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="把结构化 Markdown 转成可被 scripts/build.py 直接发布的文章源文件",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：python scripts/md2article.py draft.md --stdout",
    )
    parser.add_argument("inputs", nargs="+", help="Markdown 文件（可多个）")
    parser.add_argument("-o", "--output", help="单文件输入时指定输出路径")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR),
                        help=f"输出目录（默认 {DEFAULT_OUTPUT_DIR.relative_to(ROOT)}）")
    parser.add_argument("--slug", help="指定 slug（默认取输入文件名）")
    parser.add_argument("--stdout", action="store_true", help="输出到标准输出，不写文件")
    parser.add_argument("--check", action="store_true", help="只转换并校验，不写文件")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的目标文件")
    parser.add_argument("--import-images", action="store_true",
                        help=f"把本地图片转存到 assets/images/ 并改写路径（单图上限 {MAX_IMAGE_BYTES // 1024 // 1024} MB）")
    for key in ("title", "subtitle", "author", "date", "updated",
                "category", "layout", "summary", "status"):
        parser.add_argument(f"--{key}", dest=f"meta_{key}", help=f"覆盖 front matter 的 {key}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if len(args.inputs) > 1 and args.output:
        print("错误：-o/--output 只能用于单个输入文件", file=sys.stderr)
        return 2

    overrides = {
        key: getattr(args, f"meta_{key}")
        for key in FIELD_ORDER if getattr(args, f"meta_{key}")
    }
    out_dir = Path(args.output_dir).resolve()
    failed = False

    for raw in args.inputs:
        source = Path(raw)
        if not source.is_file():
            print(f"× 找不到输入文件：{source}", file=sys.stderr)
            failed = True
            continue

        try:
            text = source.read_text(encoding="utf-8-sig")
            report = ""
            if args.import_images:
                text, report = import_local_images(
                    text, source.resolve(), ROOT / ASSETS_REL_DIR,
                    dry_run=args.stdout or args.check)
            result, meta, ctx = convert(text, overrides, source.stem)
        except (ValueError, OSError) as error:
            print(f"× {source.name}：{error}", file=sys.stderr)
            failed = True
            continue

        slug = args.slug or normalize_slug(source.stem)
        errors = validate(meta, result.split("---", 2)[-1], slug)
        for warning in ctx.warnings:
            print(f"  ! {source.name}：{warning}", file=sys.stderr)

        if errors:
            failed = True
            for error in errors:
                print(f"× {source.name}：{error}", file=sys.stderr)
            continue

        if args.stdout or args.check:
            stream = sys.stdout
            if args.check:
                print(f"✓ {source.name} → {slug}.html 校验通过", file=stream)
                print(f"  标题：{meta.get('title')}　字数（近似）：{len(result)}", file=stream)
                if report:
                    print(f"  图片：{report}（--check 不写文件）", file=stream)
            else:
                stream.write(result)
            continue

        target = Path(args.output) if args.output else out_dir / f"{slug}.html"
        if not target.is_absolute():
            target = (Path.cwd() / target).resolve()
        target = target.resolve()
        shown = target.relative_to(ROOT) if target.is_relative_to(ROOT) else target
        if target.exists():
            unchanged = target.read_text(encoding="utf-8") == result
            if unchanged:
                # 幂等：内容一致时不重写，避免改动时间戳和触发无关构建
                print(f"= {source.name} → {shown} 内容未变化，跳过写入")
                continue
            if not args.force:
                print(f"× {target} 已存在且内容不同；确认覆盖请加 --force", file=sys.stderr)
                failed = True
                continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(result, encoding="utf-8")
        extra = f"（{report}）" if report else ""
        print(f"✓ {source.name} → {shown}{extra}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
