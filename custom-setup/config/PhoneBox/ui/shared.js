/* Shared PhoneBox Monochrome Noir HUD helpers + motion utilities (GSAP / Anime).
 * Intentionally avoids claiming short top-level names like `$`
 * so widget <script> blocks in the same window scope never collide.
 */

function esc(s) {
  return String(s ?? "").replace(/[&<>"]/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
  });
}

function fmtTok(n) {
  n = Number(n ?? 0);
  if (!Number.isFinite(n)) return "0";
  if (n >= 1e9) {
    return (n / 1e9).toFixed(2).replace(/\.00$/, "").replace(/(\.\d)0$/, "$1") + "B";
  }
  if (n >= 1e8) return Math.round(n / 1e6) + "M";
  if (n >= 1e6) return (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M";
  if (n >= 1e4) return Math.round(n / 1e3) + "K";
  if (n >= 1e3) return (n / 1e3).toFixed(1).replace(/\.0$/, "") + "K";
  return String(Math.round(n));
}

function fmtB(b) {
  b = Number(b ?? 0);
  if (!Number.isFinite(b) || b <= 0) return "0 B";
  var units = ["B", "KB", "MB", "GB", "TB"];
  var i = 0;
  while (b >= 1024 && i < units.length - 1) {
    b /= 1024;
    i++;
  }
  return (i >= 2 ? b.toFixed(1) : Math.round(b)) + " " + units[i];
}

function fmtGb(gb) {
  if (gb == null || gb === "") return "\u2013";
  var n = Number(gb);
  if (!Number.isFinite(n)) return "\u2013";
  return (n < 10 ? n.toFixed(1) : n.toFixed(0)) + "G";
}

function fmtEta(s) {
  if (s == null) return "\u221e";
  var n = Number(s);
  if (!Number.isFinite(n) || n < 0 || n >= 8640000) return "\u221e";
  n = Math.floor(n);
  if (n < 60) return n + "s";
  var m = Math.floor(n / 60);
  var h = Math.floor(m / 60);
  return h > 0 ? h + "h " + (m % 60) + "m" : m + "m " + (n % 60) + "s";
}

function fmtAgo(ts) {
  if (!ts) return "";
  var n = Number(ts);
  if (!Number.isFinite(n) || n <= 0) return "";
  var d = Math.max(0, Math.floor(Date.now() / 1000 - n));
  if (d < 5) return "now";
  if (d < 60) return d + "s";
  if (d < 3600) return Math.floor(d / 60) + "m";
  return Math.floor(d / 3600) + "h";
}

function fmtUptime(sec) {
  if (sec == null) return "\u2013";
  var n = Number(sec);
  if (!Number.isFinite(n) || n < 0) return "\u2013";
  n = Math.floor(n);
  var m = Math.floor(n / 60);
  var h = Math.floor(m / 60);
  var d = Math.floor(h / 24);
  if (d > 0) return d + "d " + (h % 24) + "h";
  if (h > 0) return h + "h " + (m % 60) + "m";
  return m + "m";
}

function applyNebula(p) {
  var neb = p && p.nebula && (p.nebula.data || p.nebula);
  var cols = neb && neb.colors;
  if (!cols || typeof cols !== "object") return;
  if (
    typeof document === "undefined" ||
    !document.documentElement ||
    !document.documentElement.style
  ) {
    return;
  }
  var style = document.documentElement.style;
  var map = {
    background: "--nb-bg",
    surface: "--nb-surface",
    text: "--nb-text",
    muted: "--nb-muted",
    accent: "--nb-accent",
    border: "--nb-border",
    red: "--nb-red",
    green: "--nb-green",
    yellow: "--nb-yellow"
  };
  for (var key in map) {
    if (
      Object.prototype.hasOwnProperty.call(map, key) &&
      typeof cols[key] === "string" &&
      /^#[0-9a-fA-F]{3,8}$/.test(cols[key].trim())
    ) {
      style.setProperty(map[key], cols[key].trim());
    }
  }
  if (neb && neb.mode === "monochrome") {
    style.setProperty("--nb-teal", "#ffffff");
  }
}

var pbFx = (function () {
  var numState = Object.create(null);

  function staggerIn(targets, opts) {
    opts = opts || {};
    try {
      if (typeof gsap === "undefined" || !targets) return;
      gsap.fromTo(
        targets,
        { opacity: 0, y: opts.y != null ? opts.y : 7 },
        {
          opacity: 1,
          y: 0,
          duration: opts.duration != null ? opts.duration : 0.42,
          stagger: opts.stagger != null ? opts.stagger : 0.05,
          ease: opts.ease || "power3.out",
          overwrite: "auto",
          clearProps: "transform"
        }
      );
    } catch (_) {}
  }

  function tweenWidth(el, pct) {
    if (!el || !el.style) return;
    var val = Math.max(0, Math.min(100, Number(pct) || 0)).toFixed(1) + "%";
    try {
      if (typeof gsap !== "undefined") {
        gsap.to(el, { width: val, duration: 0.48, ease: "power2.out", overwrite: "auto" });
        return;
      }
    } catch (_) {}
    el.style.width = val;
  }

  function tweenNum(key, el, target, fmtFn) {
    if (!el) return;
    var num = Number(target);
    if (!Number.isFinite(num)) {
      el.textContent = fmtFn ? fmtFn(target) : String(target ?? "\u2013");
      return;
    }
    try {
      if (typeof gsap === "undefined") {
        el.textContent = fmtFn(num);
        return;
      }
      var st = numState[key] || (numState[key] = { v: num });
      if (Math.abs(st.v - num) < 0.01) {
        st.v = num;
        el.textContent = fmtFn(num);
        return;
      }
      gsap.to(st, {
        v: num,
        duration: 0.45,
        ease: "power2.out",
        overwrite: "auto",
        onUpdate: function () {
          el.textContent = fmtFn(st.v);
        },
        onComplete: function () {
          st.v = num;
          el.textContent = fmtFn(num);
        }
      });
    } catch (_) {
      el.textContent = fmtFn(num);
    }
  }

  function drawRings(root) {
    try {
      if (typeof anime === "undefined" || !root || !root.querySelectorAll) return;
      var els = root.querySelectorAll(".ring-prog");
      if (!els || !els.length) return;
      anime.remove(els);
      anime({
        targets: els,
        strokeDashoffset: function (el) {
          var c = parseFloat(el.getAttribute("data-c") || "84.82");
          var to = parseFloat(el.getAttribute("data-to") || "0");
          return [c, to];
        },
        duration: 680,
        delay: anime.stagger(55),
        easing: "easeOutCubic"
      });
    } catch (_) {}
  }

  function pulseLoader(root) {
    try {
      if (typeof anime === "undefined" || !root || !root.querySelectorAll) return;
      var dots = root.querySelectorAll(".loader-dot");
      if (!dots || !dots.length) return;
      anime.remove(dots);
      anime({
        targets: dots,
        opacity: [0.2, 1],
        scale: [0.85, 1.2],
        duration: 540,
        delay: anime.stagger(130),
        direction: "alternate",
        loop: 4,
        easing: "easeInOutSine"
      });
    } catch (_) {}
  }

  try {
    if (typeof gsap !== "undefined" && gsap.ticker) {
      if (gsap.ticker.fps) gsap.ticker.fps(60);
      if (gsap.ticker.lagSmoothing) gsap.ticker.lagSmoothing(500, 33);
      if (typeof document !== "undefined" && document.addEventListener) {
        document.addEventListener("visibilitychange", function () {
          try {
            if (document.hidden && gsap.ticker.sleep) gsap.ticker.sleep();
            else if (!document.hidden && gsap.ticker.wake) gsap.ticker.wake();
          } catch (_) {}
        });
      }
    }
  } catch (_) {}

  var aodState = null;
  function setAodDim(active) {
    var next = Boolean(active);
    if (aodState === next) return;
    aodState = next;
    try {
      if (typeof window !== "undefined" && window.__pbCustomAod) return;
      var wrap = typeof document !== "undefined" ? document.getElementById("el-wrap") || document.body : null;
      if (!wrap) return;
      if (typeof gsap !== "undefined") {
        gsap.to(wrap, {
          opacity: next ? 0.08 : 1,
          duration: next ? 0.65 : 0.38,
          ease: next ? "power2.inOut" : "power2.out",
          overwrite: "auto"
        });
      } else if (wrap.style) {
        wrap.style.opacity = next ? "0.08" : "1";
      }
    } catch (_) {}
  }

  return {
    staggerIn: staggerIn,
    tweenWidth: tweenWidth,
    tweenNum: tweenNum,
    drawRings: drawRings,
    pulseLoader: pulseLoader,
    setAodDim: setAodDim
  };
})();

var pbLink = (function () {
  var lastContact = Date.now();
  var sawPacket = false;

  function touch() {
    lastContact = Date.now();
    sawPacket = true;
  }

  function ageMs() {
    return Math.max(0, Date.now() - lastContact);
  }

  function isOffline(thresholdMs) {
    return ageMs() >= (thresholdMs || 10000);
  }

  function hasSeenPacket() {
    return sawPacket;
  }

  return {
    touch: touch,
    ageMs: ageMs,
    isOffline: isOffline,
    hasSeenPacket: hasSeenPacket
  };
})();

if (typeof phonebox !== "undefined" && phonebox.on) {
  phonebox.on("state", function (s) {
    if (s && typeof s === "object" && (s.pc || s.ts || s.host)) {
      pbLink.touch();
    }
  });
  phonebox.on("push", function (p) {
    applyNebula(p);
    if (p && typeof p === "object") {
      if (p.nebula || p.agentwork || p.weather || p.topprocs) {
        pbLink.touch();
      }
      if (p.fullscreen !== undefined && p.fullscreen !== null) {
        var fs = p.fullscreen && typeof p.fullscreen === "object" && "data" in p.fullscreen
          ? Boolean(p.fullscreen.data)
          : Boolean(p.fullscreen);
        pbFx.setAodDim(fs);
      }
    }
  });
}
