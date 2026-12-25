#!/usr/bin/env python3
"""静态站点构建脚本：Jinja2 模板 + content/ 文章 → dist/ 纯静态站点。

用法：
    python scripts/build.py                  # 构建（草稿不生成）
    python scripts/build.py --include-drafts # 连同草稿一起构建（本地预览用）
    python scripts/build.py --no-clean       # 保留 dist/ 既有文件（不建议）
    python scripts/build.py --check          # 构建后额外做严格校验（默认已校验）

内容模型：
    content/articles/<slug>.html
        ---
        title: 标题
        subtitle: 副标题（可选）
        author: 作者（可选）
        date: 2026-12-01
        updated: 2026-12-05（可选）
        category: 随笔
        layout: literary | essay
        summary: 摘要
        status: published | sample | draft
        ---
        <p>正文 HTML 片段</p>

    published → 生成页面 + 进入首页索引
    sample    → 生成页面 + noindex，不进入索引
    draft     → 默认不生成；--include-drafts 时生成并 noindex

安全策略（原子构建）：
- 先渲染到临时目录 .build-tmp/，校验通过后才替换 dist/。
- 构建失败时 dist/ 保持上一次成功的结果，线上/预览不会变成空站。
- 构建只读取源文件，从不写回 content/。
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

try:
    from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
except ImportError:  # pragma: no cover
    sys.exit("缺少依赖：jinja2。请先执行：python -m pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = ROOT / "templates"
CONTENT_ARTICLES = ROOT / "content" / "articles"
CONFIG_FILE = ROOT / "config" / "site.json"
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / ".build-tmp"

STATIC_DIRS = ("css", "js", "assets")
STATIC_FILES = (".nojekyll",)

# 非文章页面（文章页由 content/articles/ 自动发现并渲染）
PAGES = [
    {
        "template": "pages/index.html",
        "output": "index.html",
        "active": "home",
        "body_class": "page page--home",
        "end_mark": "End of Index",
        "theme_toggle": True,
        "home_panel": True,
    },
    {
        "template": "pages/about.html",
        "output": "pages/about.html",
        "active": "about",
        "body_class": "page",
        "end_mark": "About",
        "theme_toggle": True,
    },
]

ARTICLE_OUTPUT_DIR = "pages/articles"
ARTICLE_TEMPLATE = "article.html"
ARTICLE_SKIP_PREFIX = "_"
READING_CHARS_PER_MINUTE = 350
ENGLISH_WORDS_PER_MINUTE = 220
STATUS_LABELS = {"sample": "示例", "draft": "草稿"}
MONTHS_EN = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)

# 文章页界面文案。默认语言（config/site.json → site.lang）沿用中文；
# 其他语言的完整文案放在 config/site.json → locales.<lang>.ui，
# 仅在该语言的页面渲染时使用，不改动全站默认界面。
DEFAULT_UI = {
    "skipToContent": "跳到主要内容",
    "skipToArticle": "跳到正文",
    "mainNavLabel": "主导航",
    "navMenuOpen": "打开导航菜单",
    "navMenuClose": "关闭导航菜单",
    "pendingPageTitle": "页面待创建",
    "footerTextSeparator": "：",
    "shareAndBookmarkLabel": "分享与收藏",
    "backToIndex": "返回文章索引",
    "backArrow": "← ",
    "readerSettings": "阅读设置",
    "panelTitle": "Reading Preferences",
    "panelTitleAlt": "阅读设置",
    "panelCloseLabel": "收起阅读设置",
    "groupSize": "字号",
    "groupSizeAlt": "SIZE",
    "groupWidth": "阅读宽度",
    "groupWidthAlt": "WIDTH",
    "groupFont": "字体",
    "groupFontAlt": "TYPEFACE",
    "groupWeight": "字重",
    "groupWeightAlt": "WEIGHT",
    "groupTheme": "阅读主题",
    "groupThemeAlt": "THEME",
    "sizeSmallerLabel": "减小字号",
    "sizeLargerLabel": "增大字号",
    "sizeLiveTemplate": "当前字号 {n} 像素",
    "widthNarrow": "窄幅",
    "widthStandard": "标准",
    "widthWide": "宽幅",
    "fontSerif": "宋体",
    "fontSans": "黑体",
    "weightNormal": "常规",
    "weightHeavy": "厚重",
    "themeLight": "明亮",
    "themePaper": "纸张",
    "themeDark": "夜间",
    "panelHint": "设置自动保存至本机浏览器",
    "panelReset": "恢复默认",
    "metaAuthor": "作者",
    "metaPublished": "发布",
    "metaUpdated": "更新",
    "readingPrefix": "阅读 约 ",
    "readingSuffix": " 分钟",
    "shareLabelRail": "Share",
    "shareLabelEnd": "分享本文",
    "shareCopyAria": "复制本文永久链接",
    "shareCopyText": "复制",
    "shareCopied": "已复制",
    "shareClipboardError": "无法访问剪贴板，请手动复制地址栏链接",
    "shareNativeAria": "使用系统分享",
    "shareNativeText": "分享",
    "shareFavAria": "收藏本页",
    "shareFavActiveAria": "取消收藏本页",
    "shareFavText": "收藏",
    "shareFavActiveText": "已收藏",
    "shareStatusFavOn": "已收藏，可在本机浏览器找回",
    "shareStatusFavOff": "已取消收藏",
    "tocLabel": "文章目录",
    "tocTitle": "目录",
    "tocTitleAlt": "Contents",
    "tocFabAria": "打开文章目录",
    "tocFabText": "目录",
    "tocSheetTitle": "文章目录",
    "tocCloseAria": "关闭目录",
    "tocReadPrefix": "已读 ",
    "tocReadSuffix": "%",
    "articleEnd": "End",
}

# 仅这些界面文案会交给前端脚本（通过 <body data-i18n>，只在非默认语言页面输出）。
JS_UI_KEYS = (
    "sizeLiveTemplate",
    "shareCopied",
    "shareCopyText",
    "shareClipboardError",
    "shareFavAria",
    "shareFavActiveAria",
    "shareFavText",
    "shareFavActiveText",
    "shareStatusFavOn",
    "shareStatusFavOff",
)

EXTERNAL_PREFIXES = ("http://", "https://", "#", "mailto:", "tel:")
LINK_PATTERN = re.compile(r'(src|href)="([^"]+)"')
TAG_PATTERN = re.compile(r"<[^>]+>")


# ── 配置与模板环境 ─────────────────────────────────────────────────────────
def load_config() -> dict:
    if not CONFIG_FILE.exists():
        sys.exit("缺少配置文件：config/site.json")
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        sys.exit(f"config/site.json 解析失败：{error}")


def make_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(("html", "xml")),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )


def rel_prefix_for(output: str) -> str:
    return "../" * output.count("/")


def make_url(rel_prefix: str):
    def url(path: str) -> str:
        if not path:
            return ""
        if path.startswith(EXTERNAL_PREFIXES):
            return path
        return f"{rel_prefix}{path}"

    return url


# ── 文章源解析 ─────────────────────────────────────────────────────────────
def parse_front_matter(text: str, source: Path) -> tuple[dict, str]:
    if not text.lstrip().startswith("---"):
        raise ValueError(f"{source.name}：缺少 front matter（文件开头需要 --- 分隔的元信息）")
    stripped = text.lstrip()
    end = stripped.find("\n---", 3)
    if end == -1:
        raise ValueError(f"{source.name}：front matter 未闭合（缺少结束的 ---）")

    head = stripped[3:end]
    body = stripped[end + 4 :].lstrip("\n")

    meta: dict[str, str] = {}
    for raw_line in head.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if value[:1] in {'"', "'"} and value[-1:] == value[:1]:
            value = value[1:-1]
        meta[key.strip()] = value
    return meta, body


def strip_html(html: str) -> str:
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = TAG_PATTERN.sub(" ", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", text).strip()


def estimate_reading_minutes(body: str, lang: str = "zh-CN") -> int:
    text = strip_html(body)
    if not lang.lower().startswith("zh"):
        words = len(re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?", text))
        return max(1, math.ceil(words / ENGLISH_WORDS_PER_MINUTE))
    cjk = len(re.findall(r"[\u3400-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z0-9]+", text))
    return max(1, math.ceil((cjk + latin * 2) / READING_CHARS_PER_MINUTE))


def format_article_date(value: str, localized: bool) -> tuple[str, str]:
    """返回 (显示文本, datetime 属性值)。仅非默认语言页面改用英文长日期。"""
    if not value:
        return "", ""
    iso = value.replace("/", "-")
    if not localized:
        return value, iso
    try:
        parsed = datetime.strptime(iso, "%Y-%m-%d")
    except ValueError:
        return value, iso
    return f"{MONTHS_EN[parsed.month - 1]} {parsed.day}, {parsed.year}", iso


def rewrite_body_links(body: str, rel_prefix: str) -> str:
    """把正文里的「站点根相对路径」补成当前页面的相对路径。"""

    def replace(match: re.Match) -> str:
        attr, value = match.group(1), match.group(2)
        if value.startswith(EXTERNAL_PREFIXES) or value.startswith(("../", "./")):
            return match.group(0)
        return f'{attr}="{rel_prefix}{value}"'

    return LINK_PATTERN.sub(replace, body)


REQUIRED_FIELDS = ("title", "date", "category", "layout", "summary", "status")
VALID_LAYOUTS = {"literary", "essay"}
VALID_STATUSES = {"published", "sample", "draft"}
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def load_articles(include_drafts: bool, config: dict) -> tuple[list[dict], list[str]]:
    articles: list[dict] = []
    skipped: list[str] = []
    default_language = config["site"]["lang"]
    locales = config.get("locales", {})

    if not CONTENT_ARTICLES.exists():
        return articles, ["content/articles/ 不存在，已跳过文章生成"]

    for source in sorted(CONTENT_ARTICLES.glob("*.html")):
        if source.name.startswith(ARTICLE_SKIP_PREFIX):
            continue

        slug = source.stem
        if not SLUG_PATTERN.match(slug):
            skipped.append(f"{source.name}：slug 只能用小写字母、数字与连字符，已跳过")
            continue

        try:
            meta, body = parse_front_matter(source.read_text(encoding="utf-8-sig"), source)
        except ValueError as error:
            skipped.append(str(error))
            continue

        missing = [field for field in REQUIRED_FIELDS if not meta.get(field)]
        if missing:
            skipped.append(f"{source.name}：缺少必需字段 {', '.join(missing)}，已跳过")
            continue

        if meta["layout"] not in VALID_LAYOUTS:
            skipped.append(f"{source.name}：layout 必须是 literary 或 essay，已跳过")
            continue

        status = meta["status"]
        if status not in VALID_STATUSES:
            skipped.append(f"{source.name}：status 必须是 published / sample / draft，已跳过")
            continue

        if not DATE_PATTERN.match(meta["date"]):
            skipped.append(f"{source.name}：date 必须是 YYYY-MM-DD，已跳过")
            continue

        if status == "draft" and not include_drafts:
            skipped.append(f"{source.name}：草稿，默认不生成（--include-drafts 可预览）")
            continue

        lang = meta.get("lang", "").strip() or default_language
        if lang != default_language and lang not in locales:
            skipped.append(f"{source.name}：lang={lang} 没有对应的界面语言配置，已跳过")
            continue

        localized = lang != default_language
        locale = locales.get(lang, {}) if localized else {}
        output = f"{ARTICLE_OUTPUT_DIR}/{slug}.html"
        date_display, date_iso = format_article_date(meta["date"], localized)
        updated_display, updated_iso = format_article_date(meta.get("updated", ""), localized)

        canonical_url = ""
        og_image = ""
        og_locale = ""
        if localized:
            base_url = str(config["site"].get("url", "")).rstrip("/")
            if base_url:
                canonical_url = f"{base_url}/{output}"
                image_match = re.search(r'<img[^>]+src="([^"]+)"', body, re.I)
                if image_match:
                    src = image_match.group(1)
                    og_image = src if src.startswith(("http://", "https://")) else f"{base_url}/{src.lstrip('/')}"
            og_locale = locale.get("ogLocale", lang.replace("-", "_"))

        articles.append(
            {
                "slug": slug,
                "source": source,
                "title": meta["title"],
                "subtitle": meta.get("subtitle", ""),
                "author": meta.get("author", ""),
                "date": meta["date"],
                "updated": meta.get("updated", ""),
                "date_display": date_display,
                "date_iso": date_iso,
                "updated_display": updated_display,
                "updated_iso": updated_iso,
                "category": meta["category"],
                "display_category": locale.get("categories", {}).get(meta["category"], meta["category"]) if localized else meta["category"],
                "layout": meta["layout"],
                "summary": meta["summary"],
                "status": status,
                "status_label": locale.get("statusLabels", {}).get(status, STATUS_LABELS.get(status, "")) if localized else STATUS_LABELS.get(status, ""),
                "lang": lang,
                "localized": localized,
                "body": rewrite_body_links(body, rel_prefix_for(output)),
                "reading_minutes": estimate_reading_minutes(body, lang),
                "canonical_url": canonical_url,
                "og_image": og_image,
                "og_locale": og_locale,
                "output": output,
            }
        )

    articles.sort(key=lambda item: (item["date"], item["slug"]), reverse=True)

    number = 0
    for article in articles:
        if article["status"] == "published":
            number += 1
            article["number"] = number
            article["noindex"] = False
        else:
            article["number"] = None
            article["noindex"] = True

    return articles, skipped


def build_index_context(articles: list[dict], config: dict) -> dict:
    published = [item for item in articles if item["status"] == "published"]

    counts: dict[str, int] = {}
    for article in published:
        counts[article["category"]] = counts.get(article["category"], 0) + 1
    categories = [
        {"name": name, "count": count}
        for name, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    home = dict(config["home"])
    home["sidebar"] = [
        block if block.get("kind") != "taxonomy" else {**block, "count": len(categories)}
        for block in home.get("sidebar", [])
    ]

    return {
        "articles": published,
        "categories": categories,
        "index_note": f"按日期倒序 · 共 {len(published)} 篇",
        "home": home,
    }


# ── 输出（先写临时目录，成功后再替换 dist/）──────────────────────────────
def reset_dir(path: Path) -> None:
    if path.resolve() == ROOT.resolve():
        sys.exit(f"安全检查失败：{path.name} 不能是仓库根目录")
    path.mkdir(parents=True, exist_ok=True)
    for child in path.iterdir():
        try:
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        except OSError as error:
            sys.exit(f"无法清理 {path.name}/{child.name}：{error}\n请关闭占用该文件的程序后重试。")


def copy_static(target_root: Path) -> int:
    copied = 0
    for name in STATIC_DIRS:
        source = ROOT / name
        if not source.exists():
            print(f"  ! 跳过缺失的静态目录：{name}/")
            continue
        target = target_root / name
        shutil.copytree(source, target)
        copied += sum(1 for _ in target.rglob("*") if _.is_file())
    for name in STATIC_FILES:
        source = ROOT / name
        if source.exists():
            shutil.copy2(source, target_root / name)
            copied += 1
    return copied


def build_locale_context(config: dict, lang: str) -> dict:
    """按页面语言取界面上下文；默认语言直接复用全站配置，其他语言读局部语言包。"""
    default_language = config["site"]["lang"]
    if lang == default_language:
        return {
            "site": config["site"],
            "nav": config["nav"],
            "footer": config["footer"],
            "ui": DEFAULT_UI,
            "localized": False,
        }

    pack = config.get("locales", {}).get(lang)
    if not pack:
        sys.exit(f"缺少语言配置：config/site.json → locales.{lang}")
    if not pack.get("nav") or not pack.get("footer"):
        sys.exit(f"locales.{lang} 需要完整的 nav 与 footer 配置")
    ui_pack = pack.get("ui", {})
    missing = [key for key in DEFAULT_UI if key not in ui_pack]
    if missing:
        sys.exit(f"locales.{lang}.ui 缺少界面文案：{', '.join(missing)}")

    return {
        "site": {**config["site"], **pack.get("site", {})},
        "nav": pack["nav"],
        "footer": pack["footer"],
        "ui": {**DEFAULT_UI, **ui_pack},
        "localized": True,
    }


def base_context(config: dict, rel: str, page: dict) -> dict:
    lang = page.get("lang") or config["site"]["lang"]
    locale_context = build_locale_context(config, lang)
    i18n_json = ""
    if locale_context["localized"]:
        i18n_json = json.dumps(
            {key: locale_context["ui"][key] for key in JS_UI_KEYS},
            ensure_ascii=False,
        )
    return {
        "site": locale_context["site"],
        "nav": locale_context["nav"],
        "footer": locale_context["footer"],
        "ui": locale_context["ui"],
        "i18n_json": i18n_json,
        "rel": rel,
        "url": make_url(rel),
        "page": {**page, "lang": lang},
    }


def normalize_page(page: dict) -> dict:
    """页面上下文补默认值，避免模板访问缺失字段。"""
    return {
        "active": page.get("active"),
        "body_class": page.get("body_class", "page"),
        "end_mark": page.get("end_mark", ""),
        "output": page.get("output", ""),
        "theme_toggle": bool(page.get("theme_toggle", False)),
        "home_panel": bool(page.get("home_panel", False)),
        "lang": page.get("lang"),
    }


def render_pages(env: Environment, config: dict, index_context: dict, target_root: Path) -> None:
    for page in PAGES:
        rel = rel_prefix_for(page["output"])
        context = base_context(config, rel, normalize_page(page))
        context.update(index_context)
        html = env.get_template(page["template"]).render(**context)
        target = target_root / page["output"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
        print(f"  {page['template']:<40} → dist/{page['output']}")


def render_articles(env: Environment, config: dict, articles: list[dict], target_root: Path) -> None:
    template = env.get_template(ARTICLE_TEMPLATE)
    for article in articles:
        rel = rel_prefix_for(article["output"])
        page = normalize_page(
            {
                "active": None,
                "body_class": "page page--reader",
                "end_mark": config.get("article", {}).get("default_end_mark", "End of Article"),
                "output": article["output"],
                "lang": article["lang"],
            }
        )
        context = base_context(config, rel, page)
        context["article"] = article
        html = template.render(**context)
        target = target_root / article["output"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
        print(
            f"  content/articles/{article['slug']}.html → dist/{article['output']}"
            f"  [{article['status']}{'' if article['number'] is None else ' #%02d' % article['number']}]"
        )


def check_output(target_root: Path) -> int:
    problems = 0
    html_files = list(target_root.rglob("*.html"))

    for path in html_files:
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(target_root)
        if "{{" in text or "{%" in text:
            print(f"  x 残留模板标记：{rel}")
            problems += 1
        if 'href="/' in text or 'src="/' in text:
            print(f"  x 绝对路径引用：{rel}")
            problems += 1
        for match in LINK_PATTERN.finditer(text):
            target = match.group(2)
            if target.startswith(EXTERNAL_PREFIXES):
                continue
            resolved = (path.parent / target.split("#")[0]).resolve()
            if not resolved.exists():
                print(f"  x 断链：{rel} → {target}")
                problems += 1

    if not (target_root / "index.html").exists():
        print("  x 缺少 index.html")
        problems += 1

    return problems


def commit_build() -> None:
    """把临时目录内容替换进 dist/（保留 dist 目录本身，兼容 Windows 预览占用）。"""
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    for child in DIST_DIR.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    for child in BUILD_DIR.iterdir():
        shutil.move(str(child), str(DIST_DIR / child.name))


def main() -> int:
    parser = argparse.ArgumentParser(description="构建个人网站到 dist/")
    parser.add_argument("--no-clean", action="store_true", help="保留 dist/ 既有文件（不建议）")
    parser.add_argument("--check", action="store_true", help="构建后执行严格校验（默认已校验）")
    parser.add_argument("--include-drafts", action="store_true", help="把 draft 文章也生成（本地预览用）")
    args = parser.parse_args()

    config = load_config()
    env = make_env()

    print("构建个人网站")
    reset_dir(BUILD_DIR)

    articles, skipped = load_articles(args.include_drafts, config)
    published = [item for item in articles if item["status"] == "published"]

    print(f"文章：发现 {len(articles)} 篇可生成（其中 published {len(published)} 篇）")
    for message in skipped:
        print(f"  · {message}")

    index_context = build_index_context(articles, config)

    print("页面：")
    render_pages(env, config, index_context, BUILD_DIR)

    print("文章：")
    render_articles(env, config, articles, BUILD_DIR)

    print("静态资源：")
    print(f"  {copy_static(BUILD_DIR)} 个文件")

    problems = check_output(BUILD_DIR)
    if problems:
        shutil.rmtree(BUILD_DIR, ignore_errors=True)
        print(f"\n构建失败：发现 {problems} 个问题，dist/ 未改动，仍是上一次成功的结果。")
        return 1

    if args.no_clean and DIST_DIR.exists():
        for child in BUILD_DIR.iterdir():
            destination = DIST_DIR / child.name
            if destination.is_dir():
                shutil.rmtree(destination)
            elif destination.exists():
                destination.unlink()
            shutil.move(str(child), str(destination))
        shutil.rmtree(BUILD_DIR, ignore_errors=True)
    else:
        commit_build()
        shutil.rmtree(BUILD_DIR, ignore_errors=True)

    total = sum(1 for _ in DIST_DIR.rglob("*") if _.is_file())
    print(
        f"\n完成：dist/ 共 {total} 个文件，"
        f"页面 {len(PAGES)} + 文章 {len(articles)}，校验通过。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
