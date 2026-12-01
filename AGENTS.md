# AGENTS.md

本文件约束后续 AI Agent 在本仓库内的开发行为。开始任何改动前请完整阅读。

## 一、项目定位

面向 GitHub Pages 部署的个人静态网站。当前处于工程初始化阶段：目录结构、最小可运行页面、基础样式变量、交互入口与文档已就绪，视觉风格与正式内容尚未确定。

## 二、技术栈与硬性约束

- 只使用原生 HTML5、CSS3、JavaScript。
- 不引入任何前端框架（React / Vue / Svelte / Angular 等）、CSS 框架（Tailwind、Bootstrap 等）、UI 组件库、包管理器依赖或构建工具（Vite / webpack / esbuild 等）。
- 不引入服务端代码、数据库、API 网关或需要运维的中间件。
- 不自行下载第三方字体、图片、图标、音视频素材；需要素材时先向用户确认来源与授权。
- 资源引用一律使用相对路径，禁止以 `/` 开头的根路径引用，以保证 `https://<用户名>.github.io/<仓库名>/` 子路径部署可用。

## 三、目录约定

```
personal-website/
├── index.html          首页
├── pages/              二级页面
├── css/reset.css       样式重置（只做归一化）
├── css/style.css       全局样式与设计变量
├── js/main.js          交互逻辑入口
├── assets/images       图片
├── assets/icons        图标
├── assets/fonts        字体
├── assets/media        音视频
├── docs/DEVELOPMENT.md 开发与部署文档
├── .nojekyll           禁用 Jekyll
├── .gitignore
├── AGENTS.md
└── README.md
```

- 新页面放入 `pages/`，资源引用加 `../` 前缀。
- 新增素材必须放入 `assets/` 下对应子目录，不得散落在根目录。
- 空目录保留 `.gitkeep`；目录首次出现真实文件后可删除该占位文件。

## 四、编码规范

### HTML

- 每个页面必须是完整文档：`<!DOCTYPE html>`、`<html lang="zh-CN">`、`<head>` 含 `charset` / `viewport` / `title` / `description`。
- 样式与脚本引用顺序：`reset.css` → `style.css` → `js/main.js`（`defer`）。
- 结构保持 `header`（含 `nav[aria-label]`）→ `main` → `footer`；每页仅一个 `<h1>`。
- 当前导航项标注 `aria-current="page"`。
- 属性值使用双引号，层级缩进两空格。

### CSS

- 设计属性（颜色、字体、间距、圆角、过渡）统一定义在 `:root` 自定义变量中，规则内不写死具体值。
- `reset.css` 不包含任何视觉风格；主题相关规则只写在 `style.css`。
- 类名采用 `block__element--modifier` 风格，保持语义化。
- 避免 `!important`；避免内联样式。

### JavaScript

- 使用 IIFE 或模块作用域包裹，避免污染全局。
- 严格模式（`"use strict"`）。
- DOM 查询与监听在 `DOMContentLoaded` 之后执行，脚本以 `defer` 引入。
- 不引入外部 CDN 脚本。

## 五、阶段边界

- 当前阶段已完成工程初始化。**不得自行进入下一阶段**，包括：确定视觉风格、批量生成文章内容、填充虚构个人信息、开发复杂交互功能。
- 视觉风格、文案内容、页面清单等决策需由用户明确下达后再实施。
- 用户未明确要求的重构、依赖引入、目录调整一律不做。

## 六、安全与 Git 约束

- 未经用户明确授权，禁止执行 `git push`、修改远程仓库地址、部署站点、创建 Release。
- 提交前先查看 `git status` 与 `git diff`，只提交本任务范围内的文件。
- 已存在的工程文件不得覆盖或删除；如需改动，先说明原因与影响范围。
- `.gitignore` 中已排除缓存与临时文件，不得为提交便利而放宽排除规则。

## 七、交付与验证

- 每次改动后通过 `python -m http.server 8000` 在 <http://localhost:8000> 验证。
- 验证项：页面可打开、导航双向跳转正常、样式与脚本均返回 200、浏览器控制台无报错。
- 交付说明需包含：改动文件清单、验证结果、遗留问题。
