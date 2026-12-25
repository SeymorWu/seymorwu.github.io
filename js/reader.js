/* ==========================================================================
   reader.js — 文章阅读器交互
   ──────────────────────────────────────────────────────────────────────────
   功能：字号（16–26px，步长 1）、阅读宽度（620/760/920）、正文字体（宋/黑）、
         正文字重（常规/厚重）、阅读主题（明亮/纸张/夜间）、恢复默认；
         偏好写入 localStorage。
   默认：18px / 标准 / 宋体 / 常规 / 纸张
   作用域：仅文章页（.page--reader）；首页与其他页面不加载本文件。
   持久化键：yg.reader → { size, width, font, weight, theme }
   首屏无闪烁：由页面 <head> 中的内联引导脚本先行套用属性，本文件只处理交互。
   ========================================================================== */

(function () {
  "use strict";

  var STORE_KEY = "yg.reader";
  var DEFAULTS = {
    size: 18,
    width: "standard",
    font: "serif",
    weight: "normal",
    theme: "paper"
  };
  var MIN_SIZE = 16;
  var MAX_SIZE = 26;

  var root = document.documentElement;
  var strings = {};
  try {
    var i18nHost = document.body || root;
    strings = JSON.parse(i18nHost.getAttribute("data-i18n") || "{}") || {};
  } catch (error) {
    strings = {};
  }
  var state = readState();

  function uiText(key, fallback) {
    return typeof strings[key] === "string" ? strings[key] : fallback;
  }

  function readState() {
    var next = {
      size: DEFAULTS.size,
      width: DEFAULTS.width,
      font: DEFAULTS.font,
      weight: DEFAULTS.weight,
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
      if (saved.weight === "normal" || saved.weight === "heavy") {
        next.weight = saved.weight;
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
    root.setAttribute("data-reader-weight", state.weight);
    root.setAttribute("data-reader-theme", state.theme);
    root.style.setProperty("--reader-body-size", state.size + "px");
  }

  function setPressed(selector, attribute, current) {
    document.querySelectorAll(selector).forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.getAttribute(attribute) === current));
    });
  }

  function syncControls() {
    var sizeValue = document.querySelector("[data-reader-size-value]");
    if (sizeValue) {
      sizeValue.textContent = String(state.size);
    }

    var sizeLive = document.querySelector("[data-reader-size-live]");
    if (sizeLive) {
      sizeLive.textContent = uiText("sizeLiveTemplate", "当前字号 {n} 像素")
        .replace("{n}", String(state.size));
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

    setPressed("[data-reader-width-value]", "data-reader-width-value", state.width);
    setPressed("[data-reader-font-value]", "data-reader-font-value", state.font);
    setPressed("[data-reader-weight-value]", "data-reader-weight-value", state.weight);
    setPressed("[data-reader-theme-value]", "data-reader-theme-value", state.theme);
  }

  function commit() {
    applyState();
    syncControls();
    persist();
  }

  function setSize(nextSize) {
    state.size = Math.min(MAX_SIZE, Math.max(MIN_SIZE, nextSize));
    commit();
  }

  function initPanel() {
    var toggle = document.getElementById("reader-toggle");
    var panel = document.getElementById("reader-panel");
    var closeButton = document.getElementById("reader-panel-close");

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

    // 面板标题栏的 × ：与 Esc 行为一致，收起并把焦点交还触发按钮
    if (closeButton) {
      closeButton.addEventListener("click", function () {
        close(true);
      });
    }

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
        commit();
      });
    });

    document.querySelectorAll("[data-reader-font-value]").forEach(function (button) {
      button.addEventListener("click", function () {
        state.font = button.getAttribute("data-reader-font-value");
        commit();
      });
    });

    document.querySelectorAll("[data-reader-weight-value]").forEach(function (button) {
      button.addEventListener("click", function () {
        state.weight = button.getAttribute("data-reader-weight-value");
        commit();
      });
    });

    document.querySelectorAll("[data-reader-theme-value]").forEach(function (button) {
      button.addEventListener("click", function () {
        state.theme = button.getAttribute("data-reader-theme-value");
        commit();
      });
    });

    var reset = document.getElementById("reader-reset");
    if (reset) {
      reset.addEventListener("click", function () {
        state = {
          size: DEFAULTS.size,
          width: DEFAULTS.width,
          font: DEFAULTS.font,
          weight: DEFAULTS.weight,
          theme: DEFAULTS.theme
        };
        commit();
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
