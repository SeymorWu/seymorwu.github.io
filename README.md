# 个人网站

基于原生 HTML5 / CSS3 / JavaScript 构建的个人静态网站，面向 GitHub Pages 部署。

当前为**工程初始化阶段**：已完成目录结构、最小可运行页面、基础样式变量、交互入口与工程文档。视觉风格、页面清单与正式内容尚待确定。

## 项目结构

```
personal-website/
├── index.html            首页
├── pages/
│   └── about.html        关于页面（占位）
├── css/
│   ├── reset.css         浏览器默认样式重置
│   └── style.css         全局样式与设计变量
├── js/
│   └── main.js           全局交互逻辑入口
├── assets/
│   ├── images/           图片资源
│   ├── icons/            图标资源
│   ├── fonts/            字体文件
│   └── media/            音视频资源
├── docs/
│   └── DEVELOPMENT.md    开发、预览与部署说明
├── .nojekyll             禁用 GitHub Pages 的 Jekyll 构建
├── .gitignore
├── AGENTS.md             后续 AI Agent 开发约束
└── README.md
```

## 技术特性

- 原生技术栈，零框架、零第三方依赖、无构建步骤。
- 资源全部使用相对路径引用，兼容 GitHub Pages 子路径部署。
- CSS 自定义变量集中管理颜色、字体、间距等设计属性。
- 响应式基线（移动端 viewport、流式布局、`prefers-reduced-motion` 支持）。
- 基础无障碍处理：跳转链接、语义化结构、`aria-current` 导航标记。

## 本地启动

在项目根目录执行：

```powershell
python -m http.server 8000
```

然后访问：

- 首页：<http://localhost:8000/>
- 关于页：<http://localhost:8000/pages/about.html>

按 `Ctrl + C` 停止服务。端口占用时可替换为其他端口，例如 `python -m http.server 8080`。

## 部署

1. 推送代码至 GitHub 仓库（需所有者授权）。
2. 仓库 `Settings` → `Pages` → `Source` 选择 `Deploy from a branch`。
3. 分支选择 `main`，目录选择 `/ (root)`，保存。
4. 站点地址：`https://<用户名>.github.io/<仓库名>/`。

工程根目录的 `.nojekyll` 文件已禁用 Jekyll 处理。详细说明见 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)。

## 开发约定

- 不引入框架、CSS 库、构建工具与外部 CDN 资源。
- 新页面放入 `pages/`，引用上级资源使用 `../` 前缀。
- 设计属性统一写入 `css/style.css` 的 `:root` 变量。
- 交互逻辑集中在 `js/main.js`，以 `defer` 引入。
- 完整规范见 [AGENTS.md](AGENTS.md)。

## 阶段状态

| 阶段 | 内容 | 状态 |
|---|---|---|
| Phase 0 | 工程初始化 | 已完成 |
| 后续阶段 | 视觉风格、页面扩充、交互开发 | 待用户下达 |
