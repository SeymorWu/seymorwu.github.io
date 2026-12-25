# 个人网站

面向 GitHub Pages 的个人静态网站：文章、文学创作、评论与技术项目的长期归档。

视觉：International Typographic Style + Editorial Design + Archival Design + Color Blocking，品牌色克莱因蓝 `#002FA7`，字体为自托管的思源宋体（阅读）与思源黑体（界面）。

**内容驱动 + 自动发布**：文章是 `content/` 下的源文件，构建脚本生成页面、首页索引与分类统计；推送 `main` 后由 GitHub Actions 自动构建并部署。

## 当前状态

| 阶段 | 内容 | 状态 |
|---|---|---|
| Phase 0 | 工程初始化 | 已完成 |
| Phase 1 | 视觉系统与首页 | 已完成 |
| Phase 1.2 | 克莱因蓝视觉体系 + 文章阅读器 | 已完成 |
| Phase 1.3 | 公共模板化（Jinja2 + `config/site.json` + `dist/`） | 已完成 |
| Phase 1.3+ | 内容驱动的文章发布、自动索引、Actions 自动部署 | 已完成 |
| Phase 1.4 | Markdown 转文章源文件（零依赖独立脚本） | 已完成 |
| Phase 1.5 | 英文调查文章、单篇文章英文页面适配与版头响应式优化 | 已完成 |
| 后续 | Essays / Works / Projects 页面、真实内容 | 待用户下达 |

## 结构

```
personal-website/
├── content/articles/            文章源文件（front matter + HTML 正文），_template.html 为新文模板
├── templates/                   base.html · article.html · partials/ · pages/
├── config/site.json             全站公共内容（站名、期号、导航、页脚、版权、社交、Colophon、首页文案）
├── css/ js/ assets/             样式、脚本、字体与素材
├── scripts/build.py             构建：模板 + 文章 → dist
├── scripts/preview.py           一键构建 + 本地预览
├── scripts/md2article.py        Markdown → 文章源文件（可选，零第三方依赖）
├── dist/                        生成结果（.gitignore）
├── .github/workflows/deploy.yml Actions 构建与部署
└── docs/                        DESIGN.md · DEVELOPMENT.md
```

## 常用命令

```powershell
python -m pip install -r requirements.txt   # 首次
python scripts/preview.py                   # 构建 + 预览 http://localhost:8000
python scripts/preview.py --watch           # 预览 + 保存即自动重建
python scripts/build.py                     # 只构建
python scripts/preview.py --include-drafts  # 连同草稿预览
python scripts/md2article.py my-post.md     # Markdown → content/articles/my-post.html
python scripts/md2article.py my-post.md --import-images  # 同时转存 WPS 粘贴的本地图片
```

## 写一篇文章

1. 复制 `content/articles/_template.html` → `content/articles/<slug>.html`，手写 front matter 与 HTML 正文；
   或写好结构化 Markdown 后用 `python scripts/md2article.py my-post.md` 自动生成上述文件。
2. 填 front matter（`title` / `date` / `category` / `layout` / `summary` / `status`）与正文；
3. 预览确认，把 `status` 改成 `published`，提交推送。

首页索引、编号、栏目计数、分类统计、排序说明与阅读时间全部自动生成，无需改模板。
Markdown 的语义标签映射与参数见 [DEVELOPMENT.md](docs/DEVELOPMENT.md)「用 Markdown 写稿」。从 WPS/Word 粘贴的本地图片（`file:///C:\...`）用 `--import-images` 一键转存，桌面工具 `D:\个人网站资源\convert_md.bat` 里对应「转存本地图片」勾选框；两者都按内容哈希去重、可重复执行。

## 改全站内容

| 想改 | 改这个 |
|---|---|
| 站名、期号、导航、版权、页脚栏目、社交链接、Colophon | `config/site.json` |
| 首页蓝色信息块、主标题、索引标题带、边栏区块 | `config/site.json` → `home` |
| 版头/版底结构 | `templates/partials/header.html`、`footer.html` |
| 文章页结构 | `templates/article.html` |
| 颜色、字号、间距、线宽 | `css/variables.css` |
| 生成的 HTML | 不要改 `dist/` |

## 部署

`.github/workflows/deploy.yml`：推送 `main` 或手动 `workflow_dispatch` → 安装依赖 → `scripts/build.py` → 校验产物 → 上传 `dist/` → 部署。构建失败不部署。

首次需在仓库 `Settings → Pages → Source` 选择 **GitHub Actions**。

## 文档

- [docs/DESIGN.md](docs/DESIGN.md)：配色、结构线、字体、首页与阅读器参数。
- [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)：新增/修改文章、改公共内容、本地预览、正式发布、查看失败日志、首次部署设置。
- [AGENTS.md](AGENTS.md)：后续 AI Agent 的开发约束。

## 待补内容

- Essays / Works / Projects 栏目页（导航中为占位）。
- 真实文章替换现有占位内容；页脚 GitHub 地址（当前 `github.com/USERNAME`）。
