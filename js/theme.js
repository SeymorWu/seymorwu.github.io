/* theme.js — 首页 / 关于页的明暗切换
 *
 * 状态来源：localStorage 的 yg.theme（"light" | "dark"）；没有记录时跟随系统。
 * 生效方式：在 <html> 上设置 data-theme，CSS 变量随之切换。
 * 首屏防闪烁：由页面 <head> 里的内联脚本先写属性，本文件只负责交互与状态同步。
 */
(function () {
  "use strict";

  var KEY = "yg.theme";
  var root = document.documentElement;
  var button = document.querySelector("[data-theme-toggle]");
  var media = window.matchMedia("(prefers-color-scheme: dark)");

  function readStored() {
    try {
      var value = window.localStorage.getItem(KEY);
      return value === "dark" || value === "light" ? value : null;
    } catch (error) {
      return null;
    }
  }

  function writeStored(theme) {
    try {
      window.localStorage.setItem(KEY, theme);
    } catch (error) { /* 隐私模式下忽略 */ }
  }

  function systemTheme() {
    return media.matches ? "dark" : "light";
  }

  // 取「当前实际显示」的主题：有显式属性用属性，否则跟随系统
  function currentTheme() {
    var attr = root.getAttribute("data-theme");
    if (attr === "dark" || attr === "light") {
      return attr;
    }
    return systemTheme();
  }

  function syncUI(theme) {
    if (!button) {
      return;
    }
    var isDark = theme === "dark";
    button.setAttribute("aria-pressed", isDark ? "true" : "false");
    button.setAttribute("title", isDark ? "切换到日间模式" : "切换到夜间模式");
  }

  function apply(theme, persist) {
    root.setAttribute("data-theme", theme);
    if (persist) {
      writeStored(theme);
    }
    syncUI(theme);
  }

  // 初始状态：已保存 > 系统
  var stored = readStored();
  if (stored) {
    apply(stored, false);
  } else {
    root.removeAttribute("data-theme");
    syncUI(systemTheme());
  }

  // 点击切换
  if (button) {
    button.addEventListener("click", function () {
      var next = currentTheme() === "dark" ? "light" : "dark";
      apply(next, true);
    });
  }

  // 未手动选择时跟随系统变化
  var onChange = function () {
    if (!readStored()) {
      syncUI(systemTheme());
    }
  };
  if (typeof media.addEventListener === "function") {
    media.addEventListener("change", onChange);
  } else if (typeof media.addListener === "function") {
    media.addListener(onChange);
  }
})();
