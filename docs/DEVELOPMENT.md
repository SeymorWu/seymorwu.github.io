# 开发、发布与部署说明

设计参数见 [DESIGN.md](DESIGN.md)。本文件讲内容怎么放、怎么构建、怎么发布。

> 核心约定：**`content/` 放文章，`templates/` 放模板，`config/` 放全站配置，`dist/` 是自动生成的产物。**
> 日常只改前三个目录；`dist/` 不要手改，也不要提交。

## 一、目录

```
personal-website/
├── content/
│   └── articles/                文章源文件（front matter + HTML 正文）
│       ├── _template.html       新建文章时复制这个文件（下划线开头不参与构建）
│       └── *.html               文章正文，文件名即 URL slug
├── templates/
│   ├── base.html                全站基础模板（head / 版头 / main 块 / 版底 / 脚本）
│   ├── article.html             单篇文章模板（内容由构建脚本注入）
│   ├── partials/                header · footer · reader-panel · reader-bootstrap
│   └── pages/                   index · about（非文章页面）
├── config/site.json             全站公共内容
├── css/  js/  assets/           样式、脚本、字体与素材（构建时原样复制）
├── scripts/
│   ├── build.py                 构建脚本（模板 + 文章 → dist）
│   └── preview.py               一键构建 + 本地预览
├── dist/                        生成结果（.gitignore，不提交）
├── docs/                        DESIGN.md · DEVELOPMENT.md
├── .github/workflows/deploy.yml Actions 构建与部署
└── requirements.txt             构建依赖（jinja2）
```

## 二、内容模型（front matter）

每篇文章 = 文件开头两个 `---` 之间的元信息 + 其后的 HTML 正文。

```html
---
title: 文章标题
subtitle: 副标题（可选）
author: 作者（可选，留空则不显示作者项）
date: 2026-12-01
updated: 2026-12-05
category: 随笔
layout: literary
summary: 一句话摘要，显示在首页索引。
status: published
---

<p>正文第一段。</p>
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `title` | 是 | 文章标题；同时用于 `<title>` |
| `subtitle` | 否 | 副标题 |
| `author` | 否 | 作者；留空则文章头不输出作者 |
| `date` | 是 | 发布日期 `YYYY-MM-DD`，决定索引排序与编号 |
| `updated` | 否 | 更新日期 |
| `category` | 是 | 分类名，计入首页「分类索引」 |
| `layout` | 是 | `literary`（文学，首行缩进 2em）或 `essay`（评论/技术，不缩进） |
| `summary` | 是 | 摘要，显示在首页索引 |
| `status` | 是 | `published` / `sample` / `draft`，见下表 |

| status | 生成页面 | 进入首页索引 | 说明 |
|---|---|---|---|
| `published` | 是 | 是 | 正式文章 |
| `sample` | 是 | 否 | 示例/演示文章，页面加 `<meta name="robots" content="noindex">` |
| `draft` | 否（`--include-drafts` 时生成） | 否 | 草稿；本地预览可加参数查看 |

阅读时间由构建脚本按正文字数自动计算（约 350 字/分钟，四舍五入取整），不需要填写。

## 三、如何新增一篇文章

1. 复制 `content/articles/_template.html` 为 `content/articles/<slug>.html`。
   `slug` 只能用小写字母、数字与连字符，例如 `reading-notes-2026.html`。
2. 改顶部元信息，`status` 先保留 `draft`（或直接写 `published`）。
3. 写正文 HTML；需要图片时把文件放进 `assets/images/`，正文里写 `assets/images/xxx.png` 即可，
   构建脚本会自动补成正确层级的相对路径（文章页输出在 `pages/articles/` 下）。
4. 本地预览：`python scripts/preview.py --include-drafts`
5. 确认无误后把 `status` 改为 `published`，提交并推送。

**首页索引、条目编号、栏目计数、分类统计、排序说明都由构建脚本自动生成**，不需要动 `templates/pages/index.html`。

## 四、如何修改一篇文章

- 直接改 `content/articles/<slug>.html` 的元信息或正文；`slug` 不变则 URL 不变。
- 改 `date` 会改变排序与编号；改 `category` 会改变分类统计。
- 只改正文时，阅读时间会自动重算。
- 想让文章暂时下线：把 `status` 改为 `draft`（下次构建即从站点移除），或删除源文件。

## 五、如何修改全站公共内容

全部在 `config/site.json`，改完构建即可全站生效。

| 配置段 | 影响 |
|---|---|
| `site.name` / `site.issue` / `site.year` | 版头站名、期号标记、版权年份 |
| `site.subtitle` / `site.description` | 副标题与默认 meta 描述 |
| `site.author` | 全站作者名（文章内的 `author` 优先） |
| `nav[]` | 顶部导航（`label` / `href` / `key` / `pending`） |
| `footer.copyright` | 版权行，`{year}` 自动替换 |
| `footer.columns[]` | 页脚栏目及其中的链接或纯文本行 |
| `footer.social[]` | 社交链接 |
| `home.kicker` / `home.facts` / `home.title_lines` / `home.lede` | 首页蓝色信息块与主标题 |
| `home.index_heading` / `home.index_column_title` | 索引标题带与主栏栏目名 |
| `home.sidebar[]` | 边栏区块：`projects`（条目）、`updates`（更新记录）、`taxonomy`（分类索引，自动统计） |
| `home.recent` | 蓝色块内「最近作品」小展示栏：`title` 为标题，`links[]` 每条含 `label`、可选 `meta`（如 `视频 · 2026-12`）与可选 `href`；填了 `href` 才渲染为链接，外部链接加 `"external": true` 会 `target="_blank"` |

需要改版头/版底的**结构**时改 `templates/partials/header.html`、`footer.html`。

## 六、如何本地预览

```powershell
python -m pip install -r requirements.txt   # 首次
python scripts/preview.py                   # 构建 + 启动 http://localhost:8000
python scripts/preview.py --watch           # 额外监听源文件，保存即自动重建
```

| 参数 | 作用 |
|---|---|
| `--watch` | 监听 `content/`、`templates/`、`config/`、`css/`、`js/`、`assets/`，有改动就自动重建 |
| `--interval 0.5` | 监听检查间隔（秒），默认 1.0 |
| `--include-drafts` | 连同草稿一起构建与预览 |
| `--port 8080` | 换端口 |
| `--no-build` | 跳过构建，直接预览现有 `dist/`（与 `--watch` 互斥） |

`--watch` 的行为：

- 终端会打印 `[22:03:02] 检测到改动：config/site.json，开始重建…` 与重建结果；
- 构建失败时**保留上一次成功的产物**，页面继续可看，按日志里的报错修好再保存一次即可；
- 浏览器不会自动刷新，重建完成后手动 `Ctrl + F5`；
- 监听不包含 `dist/`（产物本身），所以重建不会再次触发重建。

只重建不启动：`python scripts/build.py`。

等价的原始命令：

```powershell
python scripts/build.py
python -m http.server 8000 --directory dist
```

本地构建只用于预览与自检，**不是发布的前置条件**：推送后由 Actions 构建。

## 七、如何正式发布

```powershell
git add .
git commit -m "post: 新增文章"
git push origin main
```

推送后 GitHub Actions 自动执行：

1. 检出仓库；
2. 安装 Python 3.12 与 `requirements.txt`；
3. `python scripts/build.py`；
4. 校验产物（关键文件存在、无绝对路径、导航与版头版底存在）；
5. 上传 `dist/` 为 Pages 产物；
6. 部署。

构建失败时不会部署——`deploy` job 依赖 `build`，失败即中断，线上保持上一个成功版本。

手动触发：仓库 `Actions` → 左侧 `Build and deploy site` → `Run workflow`。

## 八、如何查看构建失败日志

1. 打开仓库 `Actions` 标签页，点最新一次 `Build and deploy site` 运行；
2. 左侧选择红色的 job（通常是 `Build static site`）；
3. 展开失败的步骤（`Build site` 或 `Verify build output`）查看输出：
   - `缺少必需字段 …` → 文章的 front matter 不完整；
   - `slug 只能用小写字母…` → 文件名不合规；
   - `x 断链：…` → 正文里有指向不存在文件的链接；
   - `x 绝对路径引用：…` → 模板里出现了 `/xxx` 或 `http://localhost`；
   - `缺少 dist/index.html` → 构建脚本未成功产出页面。
4. 本地复现：`python scripts/build.py` 会输出同样的错误信息。

## 九、GitHub Pages 首次部署设置

1. 仓库 → `Settings` → `Pages`；
2. `Source` 选择 **GitHub Actions**（不是 “Deploy from a branch”）；
3. 确认 `Settings → Actions → General` 的 Workflow permissions 允许读取仓库内容（默认即可）；
4. 推送一次 `main`，在 `Actions` 里等待 `Build and deploy site` 变绿；
5. 站点地址 `https://<用户名>.github.io/<仓库名>/`（项目子路径同样可用，因为全部资源是相对路径）。

备选（不使用 Actions）：本地构建后把 `dist/` 内容推到 `gh-pages` 分支，Pages 改为从该分支部署。

## 十、构建脚本做的事

1. 读取 `config/site.json`；
2. 扫描 `content/articles/*.html`（忽略 `_` 开头的文件），解析 front matter；
3. 按 `status` 过滤：草稿默认跳过，示例标记 `noindex`；
4. 按 `date` 倒序排序，为 `published` 文章分配编号 `01…N`；
5. 计算每篇的阅读时间；
6. 渲染 `templates/pages/*` 与 `templates/article.html` → `dist/`；
7. 复制 `css/`、`js/`、`assets/`、`.nojekyll`；
8. 校验：残留 `{{ }}`、`/` 开头引用、站内断链、`index.html` 是否存在。

**原子构建**：渲染先写入临时目录 `.build-tmp/`，全部成功且校验通过后才替换 `dist/`。
因此构建失败时 `dist/` 保持上一次成功的完整结果，预览与线上都不会出现「打不开」的空站。

## 十一、自检清单

| 项 | 判定 |
|---|---|
| 构建 | `python scripts/build.py` 输出「校验通过」 |
| 文章 | 新增源文件后无需改模板，首页条目与计数自动更新 |
| 公共块 | 改 `config/site.json` 后所有页面版头/版底同步 |
| 层级路径 | 文章页资源前缀为 `../../` |
| 阅读器 | 字号 / 宽度 / 字体 / 主题、持久化、恢复默认均正常 |
| 无 JS | 版头版底为服务端 HTML，禁用 JS 仍存在 |
| 部署 | Actions 绿色，Pages 地址可访问；构建失败不部署 |

## 十二、故障排查

| 现象 | 原因 / 处理 |
|---|---|
| `缺少 front matter` | 文件开头必须是 `---`；用其他编辑器保存时可能带 BOM，脚本已兼容 UTF-8 BOM |
| 文章没出现在首页 | `status` 不是 `published`，或 `date` 缺失/格式不对 |
| 分类计数不对 | 检查各文章 `category` 拼写是否一致 |
| 改了配置页面没变 | 没重新构建：本地用 `--watch` 或在改完后跑一次 `scripts/build.py`；浏览器再 `Ctrl + F5` |
| `--watch` 不触发重建 | 改动的是 `dist/` 或 `.git/`（不在监听范围）；确认终端里出现了「检测到改动」 |
| 端口被占用 | `python scripts/preview.py --port 8080` |
| 构建报 `无法清理 dist/…` | 有程序占用 dist 内的文件，关闭后重试 |
| 页面突然打不开（空白/404） | 多半是某次构建失败；看日志里的具体报错（如 `has no attribute 'text'`），修好保存即恢复。原子构建保证 dist 不会被写坏 |
| 模板报 `'dict object' has no attribute 'xxx'` | `config/site.json` 里对应的数组元素缺字段。例如 `home.title_lines` 的每项都需要 `text`（可再加 `accent`），`home.facts` 需要 `label` + `value` |
| Pages 上 404 | `Settings → Pages → Source` 是否选了 GitHub Actions |
