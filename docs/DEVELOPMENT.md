# 开发、预览与部署说明

本文档记录工程的技术约束、本地预览方式与部署流程。

## 一、技术约束

- 原生 HTML5、CSS3、JavaScript（ES5/ES2015 级别语法，不使用编译期特性）。
- 不引入前端框架、UI 库、构建工具与第三方依赖。
- 不依赖服务端程序与数据库，全部为静态资源。
- 页面之间、样式与脚本均使用相对路径引用，保证子路径部署可用。

## 二、目录说明

| 路径 | 用途 |
|---|---|
| `index.html` | 站点首页 |
| `pages/` | 二级页面目录 |
| `css/reset.css` | 浏览器默认样式重置 |
| `css/style.css` | 全局样式与设计变量 |
| `js/main.js` | 全局交互逻辑入口 |
| `assets/images/` | 图片资源 |
| `assets/icons/` | 图标资源 |
| `assets/fonts/` | 字体文件 |
| `assets/media/` | 音视频资源 |
| `docs/` | 工程文档 |

空目录通过 `.gitkeep` 保留，向目录添加实际文件后可删除对应的 `.gitkeep`。

## 三、本地预览

在项目根目录（`personal-website/`）执行：

```powershell
python -m http.server 8000
```

浏览器访问：

- 首页：<http://localhost:8000/>
- 关于页：<http://localhost:8000/pages/about.html>

停止服务：在终端按 `Ctrl + C`。

说明：

- 直接双击 `index.html` 用 `file://` 打开也能显示内容，但相对路径的解析方式与真实部署存在差异，建议始终通过 HTTP 预览。
- 若 8000 端口被占用，可改用其他端口，例如 `python -m http.server 8080`。

## 四、新增页面约定

1. 二级页面放入 `pages/`，引用上级资源时使用 `../` 前缀。
2. 每页 `<head>` 中包含 `charset`、`viewport`、`title`、`description`，并先引 `reset.css` 再引 `style.css`。
3. 页面结构保持 `header`（含主导航）→ `main` → `footer` 三段式，`<h1>` 每页一个。
4. 导航当前项使用 `aria-current="page"` 标记。
5. 新的交互逻辑追加到 `js/main.js`，或按功能拆分为独立脚本并在页面中以 `defer` 引入。

## 五、GitHub Pages 部署

1. 将仓库推送至 GitHub（推送需仓库所有者明确授权后执行）。
2. 打开仓库 `Settings` → `Pages`。
3. `Source` 选择 `Deploy from a branch`，分支选 `main`（或 `master`），目录选 `/ (root)`。
4. 保存后等待构建完成，访问 `https://<用户名>.github.io/<仓库名>/`。

关键说明：

- 工程根目录已放置 `.nojekyll` 空文件，用于禁用 GitHub Pages 的 Jekyll 处理。缺少该文件时，以下划线或特定规则命名的文件/目录可能被忽略。
- 采用根目录部署方式时，`index.html` 必须位于仓库根目录，本工程已满足。
- 相对路径引用使站点在 `https://<用户名>.github.io/<仓库名>/` 这类子路径下同样可以正常加载样式与脚本。
- 若后续改用自定义域名，需在仓库中添加 `CNAME` 文件，并配置 DNS 记录。

## 六、故障排查

| 现象 | 排查方向 |
|---|---|
| 页面无样式 | 检查 `<link>` 路径；`pages/` 下的页面需使用 `../css/` |
| 控制台 404 | 用浏览器网络面板确认请求 URL 与实际文件路径一致 |
| 部署后样式丢失 | 检查是否误用绝对路径（以 `/` 开头），确认仓库根目录结构 |
| 中文乱码 | 确认 `<meta charset="UTF-8">` 存在且文件实际以 UTF-8 保存 |
| 提交后页面未更新 | 等待 Pages 构建（通常 1 分钟内），必要时查看仓库 Actions/Pages 状态 |
