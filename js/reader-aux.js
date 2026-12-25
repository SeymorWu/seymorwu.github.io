/* ==========================================================================
   reader-aux.js — 文章页辅助组件：分享 / 收藏 / 目录 / 阅读进度
   ──────────────────────────────────────────────────────────────────────────
   作用域：仅文章页（找不到 .article__body 时直接退出）
   依赖：无（二维码、平台分享接口均已移除）
   组件：
     1) 分享与收藏：复制永久链接、Web Share 系统分享（能力检测）、站内收藏（localStorage）
     2) 目录：由正文 h2 生成，稳定锚点 + IntersectionObserver 滚动高亮
     3) 阅读进度：右栏百分比与细进度条、移动端版头下 2px 进度条
     4) 移动端目录抽屉：浮层、遮罩、独立滚动、当前章节自动定位
   偏好键：收藏写 yg.reader.fav（{ url: { title, ts } }），不改动 yg.reader
   ========================================================================== */

(function () {
  "use strict";

  var doc = document;
  var root = doc.documentElement;
  var strings = {};
  try {
    var i18nHost = doc.body || root;
    strings = JSON.parse(i18nHost.getAttribute("data-i18n") || "{}") || {};
  } catch (error) {
    strings = {};
  }
  var articleBody = doc.querySelector(".article__body");
  if (!articleBody) {
    return;
  }

  function uiText(key, fallback) {
    return typeof strings[key] === "string" ? strings[key] : fallback;
  }

  var header = doc.querySelector(".site-header");
  var sheet = doc.getElementById("toc-sheet");
  var fab = doc.querySelector("[data-toc-open]");
  var FAV_KEY = "yg.reader.fav";
  var HEADING_SELECTOR = "h2";

  /* ── 版头高度：侧栏 sticky 与锚点补偿共用 ───────────────────────── */
  function headerHeight() {
    var value = header ? header.getBoundingClientRect().height : 0;
    return Math.round(value);
  }

  function syncHeaderHeight() {
    root.style.setProperty("--site-header-h", headerHeight() + "px");
  }

  /* ── 目录 ──────────────────────────────────────────────────────── */
  function slugify(text) {
    var base = String(text || "")
      .trim()
      .toLowerCase()
      .replace(/[\s\u3000]+/g, "-")
      .replace(/[!"#$%&'()*+,./:;<=>?@[\\\]^`{|}~。，、；：？！“”‘’（）《》【】…—·]/g, "")
      .replace(/-+/g, "-")
      .replace(/^-+|-+$/g, "");
    return base || "section";
  }

  function collectHeadings() {
    var nodes = articleBody.querySelectorAll(HEADING_SELECTOR);
    var used = {};
    var items = [];

    Array.prototype.forEach.call(nodes, function (node) {
      var text = (node.textContent || "").replace(/\s+/g, " ").trim();
      if (!text) {
        return;
      }
      var id = node.id;
      if (!id) {
        var base = slugify(text);
        id = base;
        var index = 2;
        while (used[id] || doc.getElementById(id)) {
          id = base + "-" + index;
          index += 1;
        }
        node.id = id;
      }
      used[id] = true;
      items.push({
        id: id,
        text: text,
        el: node
      });
    });

    return items;
  }

  function renderLists(items) {
    Array.prototype.forEach.call(doc.querySelectorAll("[data-toc-list]"), function (list) {
      while (list.firstChild) {
        list.removeChild(list.firstChild);
      }
      items.forEach(function (item) {
        var li = doc.createElement("li");
        li.className = "toc__item toc__item--h2";
        var link = doc.createElement("a");
        link.href = "#" + item.id;
        link.textContent = item.text;
        link.setAttribute("data-toc-target", item.id);
        li.appendChild(link);
        list.appendChild(li);
      });
    });
  }

  var activeId = null;
  var tocItems = [];

  function computeActive() {
    if (!tocItems.length) {
      return;
    }
    var line = headerHeight() + 28;
    var current = tocItems[0].id;
    tocItems.forEach(function (item) {
      if (item.el.getBoundingClientRect().top - line <= 0) {
        current = item.id;
      }
    });
    setActive(current);
  }

  function setActive(id) {
    if (!id || id === activeId) {
      return;
    }
    activeId = id;
    Array.prototype.forEach.call(doc.querySelectorAll("[data-toc-target]"), function (link) {
      var on = link.getAttribute("data-toc-target") === id;
      var li = link.parentNode;
      if (on) {
        li.classList.add("is-active");
        link.setAttribute("aria-current", "true");
      } else {
        li.classList.remove("is-active");
        link.removeAttribute("aria-current");
      }
    });
  }

  function scrollToHeading(id) {
    var target = doc.getElementById(id);
    if (!target) {
      return;
    }
    var offset = headerHeight() + 24;
    var top = target.getBoundingClientRect().top + window.pageYOffset - offset;
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: Math.max(0, top), behavior: reduce ? "auto" : "smooth" });
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, "", "#" + id);
    }
  }

  function initSpy(items) {
    tocItems = items;
    if (!items.length) {
      return;
    }
    if (!("IntersectionObserver" in window)) {
      setActive(items[0].id);
      return;
    }
    // 以 IntersectionObserver 为主触发；滚动帧里再做一次轻量校正，
    // 保证长章节、页面底部等边界情况也能正确高亮。
    var observer = new IntersectionObserver(function () {
      computeActive();
    }, {
      rootMargin: "-" + (headerHeight() + 28) + "px 0px -55% 0px",
      threshold: [0, 1]
    });
    items.forEach(function (item) {
      observer.observe(item.el);
    });
    computeActive();
  }

  /* ── 阅读进度 ──────────────────────────────────────────────────── */
  var lastPercent = -1;

  function updateProgress() {
    var rect = articleBody.getBoundingClientRect();
    var top = rect.top + window.pageYOffset;
    var height = rect.height;
    var readingLine = window.pageYOffset + headerHeight() + window.innerHeight * 0.35;
    var percent = height > 0 ? ((readingLine - top) / height) * 100 : 0;
    percent = Math.max(0, Math.min(100, Math.round(percent)));
    // 读到文末后收起浮动目录，避免压住文末分享与页脚
    var atEnd = window.pageYOffset + window.innerHeight >= top + height + 64;
    root.setAttribute("data-reader-end", atEnd ? "on" : "off");
    if (percent === lastPercent) {
      return;
    }
    lastPercent = percent;
    Array.prototype.forEach.call(doc.querySelectorAll("[data-progress-value]"), function (node) {
      node.textContent = String(percent);
    });
    Array.prototype.forEach.call(doc.querySelectorAll("[data-progress-fill]"), function (node) {
      node.style.width = percent + "%";
    });
  }

  /* ── 分享 ──────────────────────────────────────────────────────── */
  var statusTimer = null;

  function setStatus(message) {
    Array.prototype.forEach.call(doc.querySelectorAll("[data-share-status]"), function (node) {
      node.textContent = message;
      node.classList.add("is-visible");
    });
    window.clearTimeout(statusTimer);
    statusTimer = window.setTimeout(function () {
      Array.prototype.forEach.call(doc.querySelectorAll("[data-share-status]"), function (node) {
        node.classList.remove("is-visible");
      });
    }, 2400);
  }

  function pageUrl() {
    return window.location.origin + window.location.pathname + window.location.search;
  }

  /* 对外分享用的永久地址：去掉查询参数与 #锚点，指向文章本身 */
  function shareUrl() {
    return window.location.origin + window.location.pathname;
  }

  function pageTitle() {
    var raw = doc.title || "";
    var cut = raw.split("|")[0];
    return (cut || raw).trim();
  }

  function copyText(text) {
    return new Promise(function (resolve, reject) {
      function legacyCopy() {
        try {
          var area = doc.createElement("textarea");
          area.value = text;
          area.setAttribute("readonly", "");
          area.style.cssText = "position:fixed;left:-9999px;top:0";
          doc.body.appendChild(area);
          area.select();
          var ok = doc.execCommand("copy");
          doc.body.removeChild(area);
          if (ok) {
            resolve();
          } else {
            reject(new Error("copy blocked"));
          }
        } catch (error) {
          reject(error);
        }
      }

      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(resolve, legacyCopy);
      } else {
        legacyCopy();
      }
    });
  }

  function canNativeShare() {
    return typeof navigator.share === "function";
  }

  /* ── 复制链接：按钮短暂显示「已复制」 ───────────────────────────── */
  var copyTimer = null;

  function setCopyLabel(text) {
    Array.prototype.forEach.call(
      doc.querySelectorAll('[data-share-action="copy"] [data-share-label]'),
      function (node) {
        node.textContent = text;
      }
    );
  }

  function flashCopied() {
    window.clearTimeout(copyTimer);
    setCopyLabel(uiText("shareCopied", "已复制"));
    copyTimer = window.setTimeout(function () {
      setCopyLabel(uiText("shareCopyText", "复制"));
    }, 1800);
  }

  function copyShareUrl() {
    copyText(shareUrl()).then(function () {
      flashCopied();
      setStatus("");
    }, function () {
      setStatus(uiText("shareClipboardError", "无法访问剪贴板，请手动复制地址栏链接"));
    });
  }

  /* ── 系统分享：能力检测后才显示按钮 ────────────────────────────── */
  function initShareButton() {
    var buttons = doc.querySelectorAll('[data-share-action="share"]');
    if (!canNativeShare()) {
      Array.prototype.forEach.call(buttons, function (btn) {
        btn.parentNode.removeChild(btn);
      });
      return;
    }
    Array.prototype.forEach.call(buttons, function (btn) {
      btn.hidden = false;
    });
  }

  function nativeShare() {
    navigator.share({
      title: pageTitle(),
      text: pageTitle(),
      url: shareUrl()
    }).catch(function (error) {
      // 用户取消（AbortError）不提示；其他失败回退到复制链接
      if (error && error.name === "AbortError") {
        return;
      }
      copyShareUrl();
    });
  }

  function readFavorites() {
    try {
      var raw = window.localStorage.getItem(FAV_KEY);
      var parsed = raw ? JSON.parse(raw) : {};
      return parsed && typeof parsed === "object" ? parsed : {};
    } catch (error) {
      return {};
    }
  }

  function writeFavorites(map) {
    try {
      window.localStorage.setItem(FAV_KEY, JSON.stringify(map));
    } catch (error) {
      /* 隐私模式下静默失败 */
    }
  }

  function syncFavoriteUI() {
    var saved = Object.prototype.hasOwnProperty.call(readFavorites(), pageUrl());
    Array.prototype.forEach.call(doc.querySelectorAll('[data-share-action="favorite"]'), function (btn) {
      btn.setAttribute("aria-pressed", saved ? "true" : "false");
      btn.setAttribute("aria-label", saved
        ? uiText("shareFavActiveAria", "取消收藏本页")
        : uiText("shareFavAria", "收藏本页"));
      var label = btn.querySelector("[data-fav-label]");
      if (label) {
        label.textContent = saved
          ? uiText("shareFavActiveText", "已收藏")
          : uiText("shareFavText", "收藏");
      }
    });
  }

  function toggleFavorite() {
    var map = readFavorites();
    var key = pageUrl();
    if (map[key]) {
      delete map[key];
      setStatus(uiText("shareStatusFavOff", "已取消收藏"));
    } else {
      map[key] = { title: pageTitle(), ts: Date.now() };
      setStatus(uiText("shareStatusFavOn", "已收藏，可在本机浏览器找回"));
    }
    writeFavorites(map);
    syncFavoriteUI();
  }

  /* ── 目录抽屉 ──────────────────────────────────────────────────── */
  function openSheet() {
    if (!sheet) {
      return;
    }
    sheet.hidden = false;
    doc.body.classList.add("is-sheet-open");
    if (fab) {
      fab.setAttribute("aria-expanded", "true");
    }
    var scroller = sheet.querySelector("[data-toc-scroll]");
    var activeItem = sheet.querySelector(".toc__item.is-active");
    if (scroller && activeItem) {
      var itemRect = activeItem.getBoundingClientRect();
      var boxRect = scroller.getBoundingClientRect();
      var nextTop = scroller.scrollTop + (itemRect.top - boxRect.top) -
        scroller.clientHeight / 2 + itemRect.height / 2;
      scroller.scrollTop = Math.max(0, nextTop);
    }
    var closeBtn = sheet.querySelector(".toc-sheet__close");
    if (closeBtn) {
      closeBtn.focus();
    }
  }

  function closeSheet(returnFocus) {
    if (!sheet || sheet.hidden) {
      return;
    }
    sheet.hidden = true;
    doc.body.classList.remove("is-sheet-open");
    if (fab) {
      fab.setAttribute("aria-expanded", "false");
      if (returnFocus) {
        fab.focus();
      }
    }
  }

  /* ── 侧栏可见性 → 收起重复入口 ─────────────────────────────────── */
  function syncRailState() {
    var shareRail = doc.querySelector(".reader-rail--share");
    var tocRail = doc.querySelector(".reader-rail--toc");
    var shareOn = !!shareRail && window.getComputedStyle(shareRail).display !== "none";
    var tocOn = !!tocRail && window.getComputedStyle(tocRail).display !== "none";
    root.setAttribute("data-rail-share", shareOn ? "on" : "off");
    root.setAttribute("data-rail-toc", tocOn ? "on" : "off");
  }

  /* ── 初始化 ────────────────────────────────────────────────────── */
  function init() {
    syncHeaderHeight();
    syncRailState();

    var items = collectHeadings();
    if (!items.length) {
      root.setAttribute("data-toc", "empty");
    } else {
      renderLists(items);
      initSpy(items);
    }

    // 只有浏览器支持 Web Share 时才显示「分享」按钮，不支持则直接移除
    initShareButton();

    syncFavoriteUI();
    updateProgress();

    doc.addEventListener("click", function (event) {
      var target = event.target;
      var link = target.closest ? target.closest("[data-toc-target]") : null;
      if (link) {
        event.preventDefault();
        scrollToHeading(link.getAttribute("data-toc-target"));
        closeSheet(false);
        return;
      }

      var button = target.closest ? target.closest("[data-share-action]") : null;
      if (button) {
        var action = button.getAttribute("data-share-action");
        if (action === "copy") {
          copyShareUrl();
        } else if (action === "share") {
          nativeShare();
        } else if (action === "favorite") {
          toggleFavorite();
        }
        return;
      }

      if (target.closest("[data-toc-open]")) {
        openSheet();
        return;
      }

      if (target.closest("[data-toc-close]")) {
        closeSheet(true);
      }
    });

    doc.addEventListener("keydown", function (event) {
      if (event.key === "Escape") {
        closeSheet(true);
      }
    });

    var frame = 0;
    window.addEventListener("scroll", function () {
      if (frame) {
        return;
      }
      frame = window.requestAnimationFrame(function () {
        frame = 0;
        updateProgress();
        computeActive();
      });
    }, { passive: true });

    window.addEventListener("resize", function () {
      syncHeaderHeight();
      syncRailState();
      updateProgress();
      computeActive();
    });

    if (window.ResizeObserver && header) {
      new ResizeObserver(function () {
        syncHeaderHeight();
      }).observe(header);
    }
  }

  if (doc.readyState === "loading") {
    doc.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
