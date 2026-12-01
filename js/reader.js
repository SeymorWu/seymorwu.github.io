/* ==========================================================================
   reader.js — 文章阅读器交互
   ──────────────────────────────────────────────────────────────────────────
   功能：字号（16–26px，步长 1）、阅读宽度（620/760/920）、正文字体（宋/黑）、
         阅读主题（明亮/纸张/夜间）、恢复默认；偏好写入 localStorage。
   作用域：仅文章页（.page--reader）；首页与其他页面不加载本文件。
   持久化键：yg.reader → { size, width, font, theme }
   首屏无闪烁：由页面 <head> 中的内联引导脚本先行套用属性，本文件只处理交互。
   ========================================================================== */

(function () {
  "use strict";

  var STORE_KEY = "yg.reader";
  var DEFAULTS = { size: 18, width: "standard", font: "serif", theme: "paper" };
  var MIN_SIZE = 16;
  var MAX_SIZE = 26;

  var root = document.documentElement;
  var state = readState();

  function readState() {
    var next = {
      size: DEFAULTS.size,
      width: DEFAULTS.width,
      font: DEFAULTS.font,
      theme: DEFAULTS.theme
    };

    try {
      var raw = window.localStorage.getItem(STORE_KEY);
      if (!raw) {
        return next;
      }

      var saved = JSON.parse(raw);

      if (typeof saved.size === "number" && saved.size >= MIN_SIZE && saved.size <= MAX_SIZE) {
        next.size = Math.round(saved.size);
      }
      if (saved.width === "narrow" || saved.width === "standard" || saved.width === "wide") {
        next.width = saved.width;
      }
      if (saved.font === "serif" || saved.font === "sans") {
        next.font = saved.font;
      }
      if (saved.theme === "light" || saved.theme === "paper" || saved.theme === "dark") {
        next.theme = saved.theme;
      }
    } catch (error) {
      /* 隐私模式或存储损坏时静默回落默认值 */
    }

    return next;
  }

  function persist() {
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(state));
    } catch (error) {
      /* 写入失败不影响当前会话的显示 */
    }
  }

  function applyState() {
    root.setAttribute("data-reader-width", state.width);
    root.setAttribute("data-reader-font", state.font);
    root.setAttribute("data-reader-theme", state.theme);
    root.style.setProperty("--reader-body-size", state.size + "px");
  }

  function syncControls() {
    var sizeValue = document.querySelector("[data-reader-size-value]");
    if (sizeValue) {
      sizeValue.textContent = state.size + "px";
    }

    var smaller = document.querySelector('[data-reader-size="smaller"]');
    var larger = document.querySelector('[data-reader-size="larger"]');
    if (smaller) {
      smaller.disabled = state.size <= MIN_SIZE;
      smaller.setAttribute("aria-disabled", String(state.size <= MIN_SIZE));
    }
    if (larger) {
      larger.disabled = state.size >= MAX_SIZE;
      larger.setAttribute("aria-disabled", String(state.size >= MAX_SIZE));
    }

    document.querySelectorAll("[data-reader-width-value]").forEach(function (button) {
      button.setAttribute(
        "aria-pressed",
        String(button.getAttribute("data-reader-width-value") === state.width)
      );
    });
    document.querySelectorAll("[data-reader-font-value]").forEach(function (button) {
      button.setAttribute(
        "aria-pressed",
        String(button.getAttribute("data-reader-font-value") === state.font)
      );
    });
    document.querySelectorAll("[data-reader-theme-value]").forEach(function (button) {
      button.setAttribute(
        "aria-pressed",
        String(button.getAttribute("data-reader-theme-value") === state.theme)
      );
    });
  }

  function setSize(nextSize) {
    state.size = Math.min(MAX_SIZE, Math.max(MIN_SIZE, nextSize));
    applyState();
    syncControls();
    persist();
  }

  function initPanel() {
    var toggle = document.getElementById("reader-toggle");
    var panel = document.getElementById("reader-panel");

    if (!toggle || !panel) {
      return;
    }

    function open() {
      panel.hidden = false;
      toggle.setAttribute("aria-expanded", "true");
    }

    function close(returnFocus) {
      panel.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
      if (returnFocus) {
        toggle.focus();
      }
    }

    toggle.addEventListener("click", function () {
      if (panel.hidden) {
        open();
      } else {
        close(false);
      }
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !panel.hidden) {
        close(true);
      }
    });
  }

  function initControls() {
    document.querySelectorAll("[data-reader-size]").forEach(function (button) {
      button.addEventListener("click", function () {
        var step = button.getAttribute("data-reader-size") === "larger" ? 1 : -1;
        setSize(state.size + step);
      });
    });

    document.querySelectorAll("[data-reader-width-value]").forEach(function (button) {
      button.addEventListener("click", function () {
        state.width = button.getAttribute("data-reader-width-value");
        applyState();
        syncControls();
        persist();
      });
    });

    document.querySelectorAll("[data-reader-font-value]").forEach(function (button) {
      button.addEventListener("click", function () {
        state.font = button.getAttribute("data-reader-font-value");
        applyState();
        syncControls();
        persist();
      });
    });

    document.querySelectorAll("[data-reader-theme-value]").forEach(function (button) {
      button.addEventListener("click", function () {
        state.theme = button.getAttribute("data-reader-theme-value");
        applyState();
        syncControls();
        persist();
      });
    });

    var reset = document.getElementById("reader-reset");
    if (reset) {
      reset.addEventListener("click", function () {
        state = {
          size: DEFAULTS.size,
          width: DEFAULTS.width,
          font: DEFAULTS.font,
          theme: DEFAULTS.theme
        };
        applyState();
        syncControls();
        persist();
      });
    }
  }

  function init() {
    applyState();
    syncControls();
    initPanel();
    initControls();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
