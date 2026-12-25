/* header.js — 全站版头的窄屏折叠菜单
 *
 * 作用域：仅版头（[data-site-header]）；宽屏横向导航完全由 CSS 展示，不依赖脚本。
 * 状态：<header data-nav-ready data-nav-open="true|false">；按钮同步 aria-expanded / aria-label。
 * 断点：与 css/style.css 的 @media (max-width: 919px) 对应（宽屏为 min-width: 920px）。
 * 降级兼容：无 JS 时 data-nav-ready 不存在，CSS 不折叠，导航作为静态纵向列表可见。
 * 自动收起：点击导航链接 / 按 Escape（并回焦按钮）/ 切换到宽屏。
 */
(function () {
  "use strict";

  var header = document.querySelector("[data-site-header]");
  if (!header) {
    return;
  }

  var toggle = header.querySelector("[data-nav-toggle]");
  var panel = header.querySelector("[data-nav-panel]");
  if (!toggle || !panel) {
    return;
  }

  var desktop = window.matchMedia("(min-width: 920px)");
  var labelOpen = toggle.getAttribute("data-label-open") || toggle.getAttribute("aria-label") || "";
  var labelClose = toggle.getAttribute("data-label-close") || labelOpen;
  var isOpen = false;

  // inert 让收起的菜单不进入 Tab 顺序与无障碍树；旧浏览器由 visibility:hidden 兜底
  function syncInert(collapsed) {
    if (collapsed) {
      panel.setAttribute("inert", "");
    } else {
      panel.removeAttribute("inert");
    }
  }

  function setOpen(next) {
    var mobile = !desktop.matches;
    isOpen = Boolean(next) && mobile;

    toggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
    toggle.setAttribute("aria-label", isOpen ? labelClose : labelOpen);
    header.setAttribute("data-nav-open", isOpen ? "true" : "false");
    syncInert(mobile && !isOpen);
  }

  function onToggleClick() {
    if (!desktop.matches) {
      setOpen(!isOpen);
    }
  }

  function onPanelClick(event) {
    if (!isOpen) {
      return;
    }
    var target = event.target;
    var link = target && target.closest ? target.closest("a") : null;
    if (link && panel.contains(link)) {
      // 先收起再让浏览器完成跳转；未建页面（aria-disabled）由 main.js 阻止跳转，也同样收起
      setOpen(false);
    }
  }

  function onKeydown(event) {
    if (!isOpen || desktop.matches) {
      return;
    }
    if (event.key === "Escape" || event.key === "Esc") {
      setOpen(false);
      toggle.focus();
    }
  }

  function onBreakpointChange() {
    // 无论进入宽屏还是回到窄屏都复位为收起：宽屏时解除 inert，窄屏时重新惰性化面板
    setOpen(false);
  }

  header.setAttribute("data-nav-ready", "");
  setOpen(false);

  toggle.addEventListener("click", onToggleClick);
  panel.addEventListener("click", onPanelClick);
  document.addEventListener("keydown", onKeydown);

  if (typeof desktop.addEventListener === "function") {
    desktop.addEventListener("change", onBreakpointChange);
  } else if (typeof desktop.addListener === "function") {
    desktop.addListener(onBreakpointChange);
  }

  // 浏览器从往返缓存恢复页面时可能保留旧的展开状态，复位一次
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      onBreakpointChange();
    }
  });
})();
