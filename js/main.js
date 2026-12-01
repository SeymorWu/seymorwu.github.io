/* ==========================================================================
   main.js - 全局交互逻辑入口
   阶段说明：仅提供最小可用的通用行为与后续扩展挂载点，不实现超出初始化范围的功能。
   ========================================================================== */

(function () {
  "use strict";

  /**
   * 输出页脚版权年份。
   * 通过 data-current-year 标记定位，避免在 HTML 中写死年份。
   */
  function setCurrentYear() {
    var yearNodes = document.querySelectorAll("[data-current-year]");
    if (!yearNodes.length) {
      return;
    }

    var year = String(new Date().getFullYear());

    yearNodes.forEach(function (node) {
      node.textContent = year;
    });
  }

  /**
   * 标记脚本已成功加载，便于后续样式或调试使用。
   */
  function markScriptReady() {
    document.documentElement.classList.add("js-ready");
  }

  /**
   * 标记尚未建立的页面入口：阻止默认跳转，避免制造死链。
   */
  function disablePendingLinks() {
    var pendingLinks = document.querySelectorAll('a[aria-disabled="true"]');

    pendingLinks.forEach(function (link) {
      link.setAttribute("tabindex", "-1");

      link.addEventListener("click", function (event) {
        event.preventDefault();
      });
    });
  }

  function init() {
    markScriptReady();
    setCurrentYear();
    disablePendingLinks();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
