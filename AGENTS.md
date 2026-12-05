# AGENTS.md

本文件约束后续 AI Agent 在本仓库内的开发行为。**改任何内容前，先读 `docs/DESIGN.md`（设计规范）与本文件。**

## 一、工程形态（最重要）

站点是**构建生成的**：

```
content/articles/*.html  +  templates/  +  config/site.json  +  css/ js/ assets/
        └───────────── python scripts/build.py ─────────────→  dist/
```

- **只改源文件**：`content/`、`templates/`、`config/`、`css/`、`js/`、`assets/`、`docs/`。
- **绝不手改 `dist/`**：它是生成物，每次构建清空重建；已在 `.gitignore` 中，不得提交。
- 仓库根目录**没有** `index.html` / `pages/`，请勿重新创建（会与模板形成第二份真源）。
- 构建：`python scripts/build.py`（依赖仅 `jinja2`，见 `requirements.txt`）。
- 预览：`python scripts/preview.py`（构建 + 起服务）；改文件频繁时用 `--watch` 自动重建。
- 推送 `main` 后由 `.github/workflows/deploy.yml` 自动构建并部署；构建失败不部署。

## 二、项目定位

面向 GitHub Pages 的个人静态网站，用于长期发布文章、文学创作、评论与技术项目。当前：视觉系统、首页、文章阅读器、公共模板、内容驱动的构建与 Actions 自动部署均已完成。文章内容仍为明确标注的占位文本。

## 三、内容与构建约定

- 文章源文件放 `content/articles/<slug>.html`，slug 只用小写字母、数字与连字符。
- front matter 必填：`title`、`date`、`category`、`layout`、`summary`、`status`；可选：`subtitle`、`author`、`updated`。
- `layout` 只能是 `literary`（首行缩进）或 `essay`（不缩进）。
- `status`：`published`（生成 + 进索引）/ `sample`（生成 + noindex + 不进索引）/ `draft`（默认不生成）。
- 首页索引、编号、栏目计数、分类统计、排序说明、阅读时间全部由构建脚本生成，**禁止在 `templates/pages/index.html` 里硬编码条目**。
- 正文里的资源路径写「站点根相对路径」（`assets/images/x.png`），构建会按输出层级补前缀；不要手写 `../`。
- 首页蓝色块的「最近作品」条目放 `config/site.json` → `home.recent.links`，不要在模板里硬编码；`href` 留空即渲染为纯文本。
- 粒子背景在 `js/home-panel.js`，只允许原生 Canvas 2D：不引第三方动画库，且必须保留 `prefers-reduced-motion` 与页面隐藏时的暂停逻辑。
- 构建只读源文件，不得写回 `content/`。

## 四、模板与配置约定

- 页面模板 `{% extends "base.html" %}`，只覆盖指定块。
- 全站公共内容只能在 `config/site.json`；模板里不得重复硬编码站名、期号、导航、版权、页脚。
- 站内链接写站点根相对路径，由 `url()` 换算；禁止 `/` 开头。
- 未建页面在 `nav` 里标 `pending: true`。
- Jinja 为 `StrictUndefined`；可选字段用 `item.get('key')`，键名 `items` 与字典方法冲突时用 `block['items']`。
- 新增非文章页面：模板放 `templates/pages/`，在 `scripts/build.py` 的 `PAGES` 登记 `template / output / active / body_class / end_mark`。
- 新增文章**不需要**登记：文件放进 `content/articles/` 即被自动发现。

## 五、CSS / JS 规范

- 设计值一律走 `css/variables.css` 的变量（`--font/--color/--border/--space/--type/--home/--reader`）。
- 首页参数只用 `--home-*`，阅读器只用 `--reader-*`；不得通过改全局 `body`/`h1`/`p` 字号影响另一类页面。
- 不使用 `!important`；不靠追加覆盖解决冲突，改源头。
- 中文不用 `font-style: italic`；不用透明度制造低对比文字。
- 阅读器状态只写 `localStorage` 的 `yg.reader`；脚本零依赖、IIFE + 严格模式。
- 文章页 `<head>` 的阅读偏好引导脚本（`partials/reader-bootstrap.html`）必须在样式表之前。

## 六、阶段边界与版面红线

- 不擅自扩展 Essays / Works / Projects 页面；不把占位内容改写为虚构的个人经历或成果。
- 占位文本必须显式标注（「占位标题：」「占位项目：」）。
- 明暗模式分两套：首页 / 关于页用版头开关（`html[data-theme]` + `js/theme.js`）；文章页用阅读器自己的明亮 / 纸张 / 夜间三主题。两套互不干扰，不要合并。
- 结构线只用 1 / 2 / 3 / 4px；不使用阴影、渐变、玻璃拟态、发光。
- 首页至少保留一处克莱因蓝实色构成；条目不做圆角卡片、不用胶囊按钮与装饰图标。
- 允许小幅调整布局与字号，但必须同步更新 `docs/DESIGN.md` 第八节。
- 不引入其他 Python 依赖。Markdown 转换已按用户确认作为独立步骤实现于 `scripts/md2article.py`（纯标准库，不改 `requirements.txt`、不接入 `build.py`）；后续不要引入 markdown 类第三方库，也不要让 `build.py` 自动转换 `.md`。

## 七、安全与 Git 约束

- 未经用户明确授权，禁止 `git push`、修改远程地址、部署、创建 Release。
- 提交前查看 `git status` / `git diff`；`dist/` 不得提交。
- 不覆盖或删除既有源文件；确需删除先说明原因。
- `.github/workflows/deploy.yml` 是部署入口，修改需说明影响。

## 八、交付与验证

- 构建：`python scripts/build.py` 必须输出「校验通过」。
- 预览：`python scripts/preview.py`（默认 8000，`--watch` 自动重建）。
- 必查：首页与文章页可打开；新增文章后索引/计数/分类自动更新；改配置后所有页面同步；阅读器四项设置与持久化；390 / 768 / 1440 / 1920 / 2560 无横向溢出；禁用 JS 时版头版底仍在。
- 交付说明包含：改动文件、构建结果、与规范的差异、遗留问题。
