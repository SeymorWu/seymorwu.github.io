/* home-panel.js — 首页蓝色块的粒子背景
 *
 * 设计约束：
 * - 纯 Canvas 2D，无依赖、无外部资源；粒子为低透明度白点，只在色块内可见。
 * - 尊重 prefers-reduced-motion：该偏好下只画一帧静态分布，不做动画。
 * - 标签页隐藏或色块滚出视口时暂停 rAF，避免后台耗电。
 * - DPR 上限 2，粒子数量按面积计算并夹在 24–64 之间，小屏不至于过密。
 */
(function () {
  "use strict";

  var panel = document.querySelector("[data-panel-canvas]");
  if (!panel) {
    return;
  }

  var canvas = panel.querySelector(".home-panel__canvas");
  if (!canvas || !canvas.getContext) {
    return;
  }

  var ctx = canvas.getContext("2d");
  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  var particles = [];
  var width = 0;
  var height = 0;
  var dpr = 1;
  var frame = 0;
  var running = false;
  var visible = true;

  var fill = "rgba(255, 255, 255, 0.55)";

  function readFill() {
    var value = getComputedStyle(panel).getPropertyValue("--panel-particle").trim();
    return value || "rgba(255, 255, 255, 0.55)";
  }

  function seed() {
    var count = Math.max(30, Math.min(90, Math.round((width * height) / 8500)));
    particles = [];
    for (var i = 0; i < count; i += 1) {
      var radius = 0.6 + Math.random() * 1.1;
      particles.push({
        x: Math.random() * width,
        y: Math.random() * height,
        r: radius,
        vx: (Math.random() - 0.5) * 0.18,
        vy: (Math.random() - 0.5) * 0.18,
        a: 0.18 + Math.random() * 0.34
      });
    }
  }

  function resize() {
    var rect = panel.getBoundingClientRect();
    width = Math.max(1, Math.round(rect.width));
    height = Math.max(1, Math.round(rect.height));
    dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    fill = readFill();
    seed();
    draw(true);
  }

  function draw(staticFrame) {
    ctx.clearRect(0, 0, width, height);
    for (var i = 0; i < particles.length; i += 1) {
      var p = particles[i];
      ctx.globalAlpha = p.a;
      ctx.fillStyle = fill;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
      if (!staticFrame) {
        p.x += p.vx;
        p.y += p.vy;
        if (p.x < -2) { p.x = width + 2; }
        if (p.x > width + 2) { p.x = -2; }
        if (p.y < -2) { p.y = height + 2; }
        if (p.y > height + 2) { p.y = -2; }
      }
    }
    ctx.globalAlpha = 1;
  }

  function loop() {
    if (!running) {
      return;
    }
    draw(false);
    frame = window.requestAnimationFrame(loop);
  }

  function start() {
    if (running || reducedMotion.matches || !visible || document.hidden) {
      return;
    }
    running = true;
    frame = window.requestAnimationFrame(loop);
  }

  function stop() {
    running = false;
    if (frame) {
      window.cancelAnimationFrame(frame);
      frame = 0;
    }
  }

  function sync() {
    if (reducedMotion.matches) {
      stop();
      draw(true);
      return;
    }
    if (visible && !document.hidden) {
      start();
    } else {
      stop();
    }
  }

  resize();
  sync();

  if (typeof ResizeObserver === "function") {
    new ResizeObserver(function () {
      resize();
      sync();
    }).observe(panel);
  } else {
    window.addEventListener("resize", function () {
      resize();
      sync();
    });
  }

  if (typeof IntersectionObserver === "function") {
    new IntersectionObserver(
      function (entries) {
        visible = entries[0].isIntersecting;
        sync();
      },
      { threshold: 0.05 }
    ).observe(panel);
  }

  document.addEventListener("visibilitychange", sync);

  var onMotionChange = function () {
    sync();
  };
  if (typeof reducedMotion.addEventListener === "function") {
    reducedMotion.addEventListener("change", onMotionChange);
  } else if (typeof reducedMotion.addListener === "function") {
    reducedMotion.addListener(onMotionChange);
  }
})();
