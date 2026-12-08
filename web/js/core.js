/* Общий код сайта: API, шапка, фильтры, графики, ИИ-ассистент. */

(function () {
  "use strict";

  const App = (window.App = {});
  App.lang = localStorage.getItem("fa_lang") === "en" ? "en" : "ru";
  const LOCALE = App.lang === "en" ? "en-US" : "ru-RU";

  // ---------- утилиты ----------

  const esc = (v) =>
    String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  const isNum = (v) => typeof v === "number" && isFinite(v);

  function fmt(v, digits = 2) {
    if (!isNum(v)) return "—";
    return v.toLocaleString(LOCALE, { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }

  const pct = (v, digits = 1) => (isNum(v) ? fmt(v, digits) + "%" : "—");

  function fmtDate(v, withTime = false) {
    if (!v) return "—";
    const d = new Date(v);
    if (isNaN(d)) return "—";
    const opts = { day: "2-digit", month: "short", year: "numeric" };
    if (withTime) Object.assign(opts, { hour: "2-digit", minute: "2-digit" });
    return d.toLocaleString(LOCALE, opts).replace(" г.", "");
  }

  function timeAgo(v) {
    if (!v) return "никогда";
    const sec = (Date.now() - new Date(v).getTime()) / 1000;
    if (sec < 90) return "только что";
    if (sec < 3600) return Math.round(sec / 60) + " мин назад";
    if (sec < 86400) return Math.round(sec / 3600) + " ч назад";
    return Math.round(sec / 86400) + " дн назад";
  }

  const mapName = (m) => {
    if (!m) return "—";
    const s = String(m).replace(/^de_|^cs_/, "");
    return s.charAt(0).toUpperCase() + s.slice(1);
  };

  const levelBadge = (lvl) =>
    lvl ? `<span class="level l${esc(lvl)}" title="Уровень FACEIT">${esc(lvl)}</span>` : "";

  const initials = (nick) => esc(String(nick || "?").slice(0, 2));

  /** Названия карт в тексте: de_mirage -> Mirage. */
  const prettyMaps = (s) => String(s || "").replace(/\bde_([a-z0-9]+)/gi, (_, m) => m.charAt(0).toUpperCase() + m.slice(1));

  Object.assign(App, { esc, fmt, pct, fmtDate, timeAgo, mapName, levelBadge, initials, isNum, prettyMaps });

  // ---------- иконки ----------

  const I = {
    logo: '<svg viewBox="0 0 24 24" fill="none"><path d="M4 18 13 4l1.8 6.2L20 12 4 18Z" fill="#000"/></svg>',
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M12 3l1.9 5.6L19.5 10l-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.4L12 3Z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z"/></svg>',
    send: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
    refresh: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/></svg>',
    warn: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 3 2 21h20L12 3Z"/><path d="M12 10v5M12 18v.01"/></svg>',
    open: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/></svg>',
    chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>',
    list: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/></svg>',
    vs: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M7 4v16M17 4v16M3 8l4-4 4 4M13 16l4 4 4-4"/></svg>',
    target: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/></svg>',
    user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg>',
    star: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9L12 3Z"/></svg>',
    trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>',
  };
  App.icons = I;

  // ---------- API ----------

  class ApiError extends Error {
    constructor(status, code, message) {
      super(message);
      this.status = status;
      this.code = code;
    }
  }
  App.ApiError = ApiError;

  async function api(path, opts = {}) {
    let res;
    try {
      res = await fetch(path, {
        method: opts.method || "GET",
        headers: opts.body ? { "Content-Type": "application/json" } : undefined,
        body: opts.body ? JSON.stringify(opts.body) : undefined,
      });
    } catch (e) {
      throw new ApiError(0, "network", "Сервер не отвечает. Проверьте, что uvicorn запущен.");
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* пустой ответ */ }
    if (!res.ok) {
      const err = data && data.error;
      // сессия закончилась: сайт только для вошедших, ведём на вход
      if (res.status === 401 && err && err.code === "auth_required" && !location.pathname.startsWith("/login")) {
        location.href = App.loginUrl();
      }
      let msg = err ? err.message : `Ошибка ${res.status}`;
      if (!err && data && Array.isArray(data.detail)) msg = "Неверные параметры фильтра";
      throw new ApiError(res.status, err ? err.code : "http_" + res.status, msg);
    }
    return data;
  }
  App.api = api;

  function friendlyError(e) {
    if (!e) return "Неизвестная ошибка";
    const map = {
      player_not_found: "Такого игрока нет на FACEIT. Проверьте ник: регистр не важен, но буквы и цифры должны совпадать.",
      faceit_rate_limit: "FACEIT временно ограничил запросы. Подождите минуту и обновите страницу.",
      faceit_error: "FACEIT ответил ошибкой: " + e.message,
      auth_required: "Войдите в аккаунт, чтобы пользоваться ИИ-тренером и сохранять разборы.",
      db_unavailable: "База данных временно недоступна. Попробуйте через минуту.",
      internal: "Что-то пошло не так на сервере. Попробуйте ещё раз.",
    };
    return map[e.code] || e.message || "Ошибка";
  }
  App.friendlyError = friendlyError;

  function toast(text, isErr = false) {
    let host = document.querySelector(".toast-host");
    if (!host) {
      host = document.createElement("div");
      host.className = "toast-host";
      document.body.appendChild(host);
    }
    const t = document.createElement("div");
    t.className = "toast" + (isErr ? " err" : "");
    t.textContent = text;
    host.appendChild(t);
    setTimeout(() => t.remove(), 4200);
  }
  App.toast = toast;

  // ---------- аккаунт ----------

  App.me = null;
  App.aiUsage = null;
  /** Промис: текущий пользователь (или null). Шапка и страницы ждут его. */
  App.authReady = api("/api/auth/me")
    .then((r) => { App.me = r.user; App.aiUsage = r.ai || null; return r.user; })
    .catch(() => null);

  App.loginUrl = (next) => "/login?next=" + encodeURIComponent(next || location.pathname + location.search);

  App.logout = async function () {
    try { await api("/api/auth/logout", { method: "POST" }); } catch (e) { /* всё равно выходим */ }
    sessionStorage.removeItem("fa_ai_chat");
    location.href = "/";
  };

  // ---------- текущий игрок ----------

  function nickFromPath() {
    const m = location.pathname.match(/^\/player\/([^/]+)/);
    return m ? decodeURIComponent(m[1]) : null;
  }

  App.nickFromPath = nickFromPath;
  App.lastNick = () => localStorage.getItem("fa_last_nick") || "";
  App.setLastNick = (n) => n && localStorage.setItem("fa_last_nick", n);

  App.goPlayer = (nick, sub = "") => {
    nick = String(nick || "").trim();
    if (!nick) return;
    location.href = `/player/${encodeURIComponent(nick)}${sub}`;
  };

  // ---------- шапка ----------

  App.renderHeader = function (active) {
    const nick = nickFromPath() || App.lastNick();
    const q = location.pathname.startsWith("/player/") ? location.search : "";
    const p = nick ? `/player/${encodeURIComponent(nick)}` : "";
    const items = [
      ["home", "/", "Поиск"],
      ["player", p ? p + q : "", "Дашборд"],
      ["matches", p ? p + "/matches" + q : "", "Матчи"],
      ["maps", p ? p + "/maps" + q : "", "Карты"],
      ["insights", p ? p + "/insights" + q : "", "Сильные стороны"],
      ["nades", "/nades", "Раскидки"],
      ["compare", "/compare" + (nick ? "?a=" + encodeURIComponent(nick) : ""), "Сравнение"],
      ["progress", "/progress", "Прогресс"],
      ["ai", "/ai", "ИИ-инсайты"],
    ];
    const header = document.createElement("header");
    header.className = "topbar";
    const guest = active === "login";  // на странице входа меню и поиск не нужны: сайт закрыт для гостей
    header.innerHTML = `
      <div class="topbar-inner${guest ? " guest" : ""}">
        <a class="brand" href="/"><span class="brand-mark">${I.logo}</span><span>Faceit<b>Stats</b></span></a>
        <nav class="nav"${guest ? " hidden" : ""}>
          ${items.map(([k, href, label]) =>
            `<a href="${href || "#"}" class="${k === active ? "active" : ""} ${href ? "" : "disabled"}">${label}</a>`).join("")}
        </nav>
        <form class="top-search" autocomplete="off"${guest ? " hidden" : ""}>
          ${I.search}<input name="q" placeholder="Ник на FACEIT" aria-label="Поиск игрока">
        </form>
        <div class="lang-switch" role="group" aria-label="Language">
          ${["ru", "en"].map((l) => `<button type="button" data-lang="${l}" class="${App.lang === l ? "on" : ""}">${l.toUpperCase()}</button>`).join("")}
        </div>
        <div class="user-slot"></div>
      </div>`;
    header.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", () => {
      if (b.dataset.lang === App.lang) return;
      localStorage.setItem("fa_lang", b.dataset.lang);
      location.reload();
    }));
    header.querySelector(".top-search").addEventListener("submit", (e) => {
      e.preventDefault();
      App.goPlayer(e.target.q.value);
    });
    document.body.prepend(header);
    const slot = header.querySelector(".user-slot");
    App.authReady.then((user) => {
      slot.innerHTML = user
        ? `<a class="user-link${active === "account" ? " active" : ""}" href="/account" title="Личный кабинет">${I.user}<span>${esc(user.username)}</span></a>`
        : (active === "login" ? "" : `<a class="btn btn-sm btn-primary" href="${App.loginUrl()}">Войти</a>`);
    });
    // активный пункт меню виден и на узком экране, где меню прокручивается
    const act = header.querySelector(".nav a.active");
    if (act && act.scrollIntoView) act.scrollIntoView({ block: "nearest", inline: "center" });
  };

  // ---------- фильтры ----------

  const PERIODS = [
    ["", "Всё время"], ["7", "7 дней"], ["30", "30 дней"], ["90", "3 месяца"],
    ["180", "6 месяцев"], ["365", "Год"], ["custom", "Свой период"],
  ];
  const COUNTS = [["", "Все"], ["10", "10"], ["20", "20"], ["50", "50"], ["100", "100"]];
  const CS2_MAPS = ["de_mirage", "de_inferno", "de_dust2", "de_nuke", "de_ancient", "de_anubis", "de_train", "de_overpass", "de_vertigo"];

  App.readFilters = function () {
    const sp = new URLSearchParams(location.search);
    const f = {
      last_n: sp.get("last_n") || "",
      days: sp.get("days") || "",
      from: sp.get("from") || "",
      to: sp.get("to") || "",
      map: sp.get("map") || "",
    };
    if (f.days) { f.from = ""; f.to = ""; }
    return f;
  };

  App.filterQuery = function (f, extra = {}) {
    const sp = new URLSearchParams();
    for (const k of ["last_n", "days", "from", "to", "map"]) if (f[k]) sp.set(k, f[k]);
    for (const [k, v] of Object.entries(extra)) if (v) sp.set(k, v);
    const s = sp.toString();
    return s ? "?" + s : "";
  };

  App.writeFilters = function (f) {
    const keep = new URLSearchParams(location.search);
    for (const k of ["last_n", "days", "from", "to", "map"]) {
      if (f[k]) keep.set(k, f[k]); else keep.delete(k);
    }
    const s = keep.toString();
    history.replaceState(null, "", location.pathname + (s ? "?" + s : ""));
    document.querySelectorAll(".nav a").forEach((a) => {
      const href = a.getAttribute("href");
      if (href && href.startsWith("/player/")) a.setAttribute("href", href.split("?")[0] + App.filterQuery(f));
    });
  };

  App.describeFilter = function (f) {
    const parts = [];
    if (f.last_n) parts.push(`последние ${f.last_n} матчей`);
    if (f.days) parts.push((PERIODS.find((p) => p[0] === String(f.days)) || [0, `${f.days} дней`])[1].toLowerCase());
    if (f.from || f.to) parts.push(`${f.from ? "с " + fmtDate(f.from) : ""} ${f.to ? "по " + fmtDate(f.to) : ""}`.trim());
    if (f.map) parts.push(mapName(f.map));
    return parts.length ? parts.join(" · ") : "все матчи";
  };

  /** Тело запроса к ИИ: days превращаем в дату начала. */
  App.filterBody = function (f) {
    let from = f.from || null;
    if (f.days) {
      const d = new Date(Date.now() - Number(f.days) * 86400000);
      from = d.toISOString().slice(0, 10);
    }
    return { last_n: f.last_n ? Number(f.last_n) : null, from, to: f.to || null, map: f.map || null };
  };

  /**
   * Панель фильтров. opts: { maps, showMap, onChange(f), compact }
   */
  App.filterBar = function (host, f, opts = {}) {
    const showMap = opts.showMap !== false;
    const maps = Array.from(new Set([...(opts.maps || []), ...CS2_MAPS])).filter(Boolean);
    const periodVal = f.days ? String(f.days) : (f.from || f.to ? "custom" : "");

    host.className = "filters";
    host.innerHTML = `
      <div class="field">
        <label>Количество матчей</label>
        <div class="seg" data-k="last_n">
          ${COUNTS.map(([v, l]) => `<button type="button" data-v="${v}" class="${String(f.last_n) === v ? "on" : ""}">${l}</button>`).join("")}
        </div>
      </div>
      <div class="field">
        <label>Период</label>
        <select class="select" data-k="period">
          ${PERIODS.map(([v, l]) => `<option value="${v}" ${v === periodVal ? "selected" : ""}>${l}</option>`).join("")}
        </select>
      </div>
      <div class="field custom-dates" ${periodVal === "custom" ? "" : "hidden"}>
        <label>С — по</label>
        <div style="display:flex;gap:6px">
          <input type="date" class="input" data-k="from" value="${esc(f.from)}">
          <input type="date" class="input" data-k="to" value="${esc(f.to)}">
        </div>
      </div>
      ${showMap ? `
      <div class="field">
        <label>Карта</label>
        <select class="select" data-k="map">
          <option value="">Все карты</option>
          ${maps.map((m) => `<option value="${esc(m)}" ${m === f.map ? "selected" : ""}>${esc(mapName(m))}</option>`).join("")}
        </select>
      </div>` : ""}
      <div class="spacer"></div>
      <button type="button" class="btn btn-ghost btn-sm" data-reset>Сбросить</button>
    `;

    const state = Object.assign({}, f);
    const fire = () => opts.onChange && opts.onChange(Object.assign({}, state));

    host.querySelectorAll(".seg[data-k='last_n'] button").forEach((b) =>
      b.addEventListener("click", () => {
        host.querySelectorAll(".seg[data-k='last_n'] button").forEach((x) => x.classList.remove("on"));
        b.classList.add("on");
        state.last_n = b.dataset.v;
        fire();
      }));

    const custom = host.querySelector(".custom-dates");
    host.querySelector("[data-k='period']").addEventListener("change", (e) => {
      const v = e.target.value;
      custom.hidden = v !== "custom";
      if (v === "custom") {
        state.days = "";
        return; // ждём выбора дат
      }
      state.days = v;
      state.from = "";
      state.to = "";
      fire();
    });

    host.querySelectorAll("input[type=date]").forEach((inp) =>
      inp.addEventListener("change", () => {
        state[inp.dataset.k] = inp.value;
        state.days = "";
        if (state.from && state.to && state.from > state.to) {
          toast("Дата начала позже даты конца", true);
          return;
        }
        fire();
      }));

    const mapSel = host.querySelector("[data-k='map']");
    if (mapSel) mapSel.addEventListener("change", (e) => { state.map = e.target.value; fire(); });

    host.querySelector("[data-reset]").addEventListener("click", () => {
      const empty = { last_n: "", days: "", from: "", to: "", map: "" };
      Object.assign(state, empty);
      App.filterBar(host, empty, opts);
      fire();
    });
  };

  // ---------- графики (SVG, без библиотек) ----------

  function niceRange(min, max, ref) {
    if (isNum(ref)) { min = Math.min(min, ref); max = Math.max(max, ref); }
    if (min === max) { min -= 1; max += 1; }
    const pad = (max - min) * 0.08;
    return [min - pad, max + pad];
  }

  function ticks(min, max, n = 4) {
    const step = (max - min) / n;
    const mag = Math.pow(10, Math.floor(Math.log10(step)));
    const nice = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step) || step;
    const out = [];
    for (let v = Math.ceil(min / nice) * nice; v <= max + 1e-9; v += nice) out.push(+v.toFixed(6));
    return out;
  }

  /**
   * Линейный график с подсказкой при наведении.
   * cfg: { series: [{name, color, values, width, opacity, dots}], labels: [..], ref, refLabel,
   *        height, format(v), tipTitle(i) }
   */
  App.lineChart = function (host, cfg) {
    const draw = () => {
      const W = Math.max(280, host.clientWidth || 600);
      const H = cfg.height || 220;
      const pl = 44, pr = 14, pt = 12, pb = 26;
      const n = Math.max(...cfg.series.map((s) => s.values.length));
      const all = cfg.series.flatMap((s) => s.values.filter(isNum));
      if (!n || !all.length) {
        host.innerHTML = `<div class="muted" style="padding:40px 0;text-align:center">Нет данных для графика</div>`;
        return;
      }
      const [y0, y1] = niceRange(Math.min(...all), Math.max(...all), cfg.ref);
      const x = (i) => pl + (n === 1 ? (W - pl - pr) / 2 : (i * (W - pl - pr)) / (n - 1));
      const y = (v) => pt + (1 - (v - y0) / (y1 - y0)) * (H - pt - pb);
      const f = cfg.format || ((v) => fmt(v, 2));

      let svg = `<svg viewBox="0 0 ${W} ${H}" height="${H}" preserveAspectRatio="none">`;
      for (const t of ticks(y0, y1)) {
        svg += `<line class="grid-line" x1="${pl}" x2="${W - pr}" y1="${y(t)}" y2="${y(t)}"/>`;
        svg += `<text class="axis-text" x="${pl - 8}" y="${y(t) + 4}" text-anchor="end">${esc(f(t))}</text>`;
      }
      if (isNum(cfg.ref)) {
        svg += `<line class="ref-line" x1="${pl}" x2="${W - pr}" y1="${y(cfg.ref)}" y2="${y(cfg.ref)}"/>`;
        if (cfg.refLabel) svg += `<text class="axis-text" x="${W - pr}" y="${y(cfg.ref) - 5}" text-anchor="end">${esc(cfg.refLabel)}</text>`;
      }
      // подписи оси X: первая, середина, последняя
      if (cfg.labels && cfg.labels.length) {
        const idx = n > 2 ? [0, Math.floor((n - 1) / 2), n - 1] : [...Array(n).keys()];
        for (const i of idx) {
          const anchor = i === 0 ? "start" : i === n - 1 ? "end" : "middle";
          svg += `<text class="axis-text" x="${x(i)}" y="${H - 6}" text-anchor="${anchor}">${esc(cfg.labels[i] ?? "")}</text>`;
        }
      }
      cfg.series.forEach((s, si) => {
        let d = "";
        let pen = false;
        s.values.forEach((v, i) => {
          if (!isNum(v)) { pen = false; return; }
          d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
          pen = true;
        });
        svg += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2}" stroke-linejoin="round" stroke-linecap="round" opacity="${s.opacity ?? 1}"/>`;
        if (s.dots && n <= 60) {
          s.values.forEach((v, i) => {
            if (isNum(v)) svg += `<circle cx="${x(i)}" cy="${y(v)}" r="3" fill="${s.dotColor ? s.dotColor(i) : s.color}" stroke="#131315" stroke-width="1.5"/>`;
          });
        }
      });
      svg += `<line class="hover-x" x1="0" x2="0" y1="${pt}" y2="${H - pb}" stroke="#55555f" stroke-width="1" opacity="0"/>`;
      cfg.series.forEach((s, si) => {
        svg += `<circle class="hover-dot" data-s="${si}" r="5" fill="${s.color}" stroke="#0a0a0b" stroke-width="2" opacity="0"/>`;
      });
      svg += `<rect x="${pl}" y="0" width="${W - pl - pr}" height="${H}" fill="transparent" class="hit"/>`;
      svg += `</svg><div class="tooltip"></div>`;
      host.innerHTML = svg;

      const el = host.querySelector("svg");
      const tip = host.querySelector(".tooltip");
      const line = host.querySelector(".hover-x");
      const dots = host.querySelectorAll(".hover-dot");
      const hit = host.querySelector(".hit");

      const show = (evt) => {
        const rect = el.getBoundingClientRect();
        const px = ((evt.clientX - rect.left) / rect.width) * W;
        const i = Math.max(0, Math.min(n - 1, Math.round(((px - pl) / (W - pl - pr)) * (n - 1))));
        line.setAttribute("x1", x(i)); line.setAttribute("x2", x(i)); line.setAttribute("opacity", 1);
        let rows = "";
        cfg.series.forEach((s, si) => {
          const v = s.values[i];
          const dot = dots[si];
          if (isNum(v)) {
            dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(v)); dot.setAttribute("opacity", s.hideDot ? 0 : 1);
            if (!s.noTip) rows += `<div class="r"><span class="dot" style="background:${s.color}"></span>${esc(s.name)}: <b>${esc(f(v))}</b></div>`;
          } else dot.setAttribute("opacity", 0);
        });
        const title = cfg.tipTitle ? cfg.tipTitle(i) : (cfg.labels ? cfg.labels[i] : "");
        tip.innerHTML = (title ? `<div class="t">${title}</div>` : "") + rows;
        tip.classList.add("show");
        const tx = (x(i) / W) * rect.width;
        const tw = tip.offsetWidth;
        tip.style.left = Math.min(Math.max(0, tx + 12), rect.width - tw) + "px";
        tip.style.top = "4px";
        if (tx + 12 + tw > rect.width) tip.style.left = Math.max(0, tx - tw - 12) + "px";
      };
      const hide = () => {
        tip.classList.remove("show");
        line.setAttribute("opacity", 0);
        dots.forEach((d) => d.setAttribute("opacity", 0));
      };
      hit.addEventListener("mousemove", show);
      hit.addEventListener("mouseleave", hide);
      hit.addEventListener("touchstart", (e) => show(e.touches[0]), { passive: true });
    };
    draw();
    let tm;
    const ro = new ResizeObserver(() => { clearTimeout(tm); tm = setTimeout(draw, 80); });
    ro.observe(host);
  };

  App.rolling = function (values, win = 5) {
    return values.map((_, i) => {
      const slice = values.slice(Math.max(0, i - win + 1), i + 1).filter(isNum);
      return slice.length ? slice.reduce((a, b) => a + b, 0) / slice.length : null;
    });
  };

  App.legend = (items) =>
    `<div class="legend">${items.map(([c, l, dashed]) =>
      `<span><i style="background:${c};${dashed ? "opacity:.45" : ""}"></i>${esc(l)}</span>`).join("")}</div>`;

  // ---------- состояния ----------

  /** Счётчик секунд ожидания: <span data-since="timestamp">. */
  App.since = () => `<span class="chip orange" data-since="${Date.now()}">0 с</span>`;
  setInterval(() => {
    document.querySelectorAll("[data-since]").forEach((el) => {
      el.textContent = Math.round((Date.now() - Number(el.dataset.since)) / 1000) + " с";
    });
  }, 1000);

  App.loading = (text = "Загружаем статистику…") =>
    `<div class="state"><div class="loader"></div><h3>${esc(text)}</h3>
      <p>Новый игрок загружается с FACEIT при первом открытии: импорт последних 100 матчей занимает до пары минут.</p>
      ${App.since()}</div>`;

  App.errorState = (e, retry) => {
    const id = "r" + Math.random().toString(36).slice(2);
    setTimeout(() => {
      const b = document.getElementById(id);
      if (b && retry) b.addEventListener("click", retry);
    });
    const title = e && e.code === "player_not_found" ? "Игрок не найден" : "Не удалось загрузить";
    return `<div class="state"><h3>${title}</h3><p>${esc(friendlyError(e))}</p>
      <div style="display:flex;gap:8px;justify-content:center">
        ${retry ? `<button class="btn" id="${id}">${I.refresh} Повторить</button>` : ""}
        <a class="btn btn-primary" href="/">К поиску</a>
      </div></div>`;
  };

  // ---------- текст ответа ИИ (простой markdown) ----------

  App.md = function (text) {
    const inline = (s) =>
      esc(s)
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/__(.+?)__/g, "<strong>$1</strong>")
        .replace(/(^|[^*])\*(?!\s)(.+?)\*(?!\*)/g, "$1<em>$2</em>")
        .replace(/`([^`]+)`/g, "<code>$1</code>");
    const lines = String(text || "").replace(/\r/g, "").split("\n");
    let html = "";
    let list = null;
    const close = () => { if (list) { html += `</${list}>`; list = null; } };
    for (const raw of lines) {
      const line = raw.trimEnd();
      let m;
      if (!line.trim()) { close(); continue; }
      if ((m = line.match(/^\s{0,3}(#{1,4})\s+(.*)$/))) {
        close();
        html += `<h3>${inline(m[2])}</h3>`;
      } else if ((m = line.match(/^\s*[-*•]\s+(.*)$/))) {
        if (list !== "ul") { close(); html += "<ul>"; list = "ul"; }
        html += `<li>${inline(m[1])}</li>`;
      } else if ((m = line.match(/^\s*(\d+)[.)]\s+(.*)$/))) {
        const nested = /^\s{2,}/.test(line);
        if (!nested && /^\*\*.*\*\*:?$/.test(m[2].trim())) {
          close();
          html += `<h3>${esc(m[1])}. ${inline(m[2].replace(/^\*\*|\*\*:?$/g, ""))}</h3>`;
          continue;
        }
        if (list !== "ol") { close(); html += `<ol start="${m[1]}">`; list = "ol"; }
        html += `<li>${inline(m[2])}</li>`;
      } else {
        close();
        html += `<p>${inline(line.trim())}</p>`;
      }
    }
    close();
    return html;
  };

  App.parseScore = function (text) {
    const m = String(text || "").match(/(\d{1,2}(?:[.,]\d)?)\s*(?:\/|из)\s*10\b/);
    if (!m) return null;
    const v = parseFloat(m[1].replace(",", "."));
    return v >= 0 && v <= 10 ? v : null;
  };

  // ---------- отчёты ИИ (хранятся в аккаунте на сервере) ----------

  const LEGACY_REPORTS_KEY = "fa_ai_reports";

  App.reports = {
    list() { return api("/api/me/reports"); },
    get(id) { return api(`/api/me/reports/${encodeURIComponent(id)}`); },
    setDone(id, done) { return api(`/api/me/reports/${encodeURIComponent(id)}`, { method: "PATCH", body: { done } }); },
    remove(id) { return api(`/api/me/reports/${encodeURIComponent(id)}`, { method: "DELETE" }); },
    /** Разборы, сохранённые раньше только в этом браузере. */
    legacy() {
      try { return JSON.parse(localStorage.getItem(LEGACY_REPORTS_KEY)) || []; } catch (e) { return []; }
    },
    /** Переносит старые разборы из браузера в аккаунт и удаляет их из браузера. */
    async importLegacy() {
      const list = this.legacy();
      if (!list.length) return 0;
      const pick = (r) => ({
        nickname: r.nickname, question: r.question || null, filter: r.filter || {}, created: r.created,
        error: r.error || null, advice: r.advice || null, report: r.report || null, model: r.model || null,
        cached: !!r.cached, insights: r.insights || null, map_stats: r.map_stats || null, done: r.done || [],
      });
      const res = await api("/api/me/reports/import", { method: "POST", body: { reports: list.slice(0, 30).map(pick) } });
      localStorage.removeItem(LEGACY_REPORTS_KEY);
      return res.imported || 0;
    },
  };

  function aiErrorText(e) {
    const m = (e && e.message) || "";
    if (/expired|401|invalid_api_key|Incorrect API key/i.test(m)) return "ключ OpenAI истёк или недействителен. Обновите OPENAI_API_KEY в файле .env и перезапустите сервер.";
    if (/не задан/i.test(m)) return "ключ OpenAI не задан. Добавьте OPENAI_API_KEY в файл .env.";
    if (/429|quota|rate/i.test(m)) return "закончилась квота или превышен лимит OpenAI. Попробуйте позже.";
    return m || "сервис временно недоступен.";
  }
  App.aiErrorText = aiErrorText;

  /** Отказ ассистента (вопрос не про CS2 или попытка обойти правила): это ответ, а не сбой. */
  App.isRefusal = (e) => e && (e.code === "ai_off_topic" || e.code === "ai_rejected");

  /**
   * Запрос к ИИ. Нужен вход: разбор сохраняется в аккаунт, возвращается отчёт с id.
   * Если ИИ недоступен, в аккаунт сохраняется разбор по правилам с текстом ошибки.
   */
  App.askAI = async function (nickname, question, f) {
    await App.authReady;
    if (!App.me) throw new ApiError(401, "auth_required", "Войдите в аккаунт");
    const body = Object.assign(App.filterBody(f || {}), {
      question: question || null, language: App.lang, ui_filter: f || {},
    });
    const report = { nickname, question: question || "", filter: f || {}, created: new Date().toISOString() };
    try {
      const data = await api(`/api/players/${encodeURIComponent(nickname)}/ai-advice`, { method: "POST", body });
      Object.assign(report, {
        id: data.report_id, question: data.question ?? report.question,
        advice: data.advice, report: data.report, model: data.model, cached: data.cached,
        insights: data.insights, map_stats: data.map_stats,
      });
      if (App.aiUsage) App.aiUsage.left_today = Math.max(0, (App.aiUsage.left_today || 1) - (data.cached ? 0 : 1));
    } catch (e) {
      if (e.code !== "ai_unavailable") throw e;
      report.error = aiErrorText(e);
      [report.insights, report.map_stats] = await Promise.all([
        api(`/api/players/${encodeURIComponent(nickname)}/insights${App.filterQuery(f || {})}`),
        api(`/api/players/${encodeURIComponent(nickname)}/maps${App.filterQuery(f || {})}`).catch(() => []),
      ]);
      const saved = await api("/api/me/reports", { method: "POST", body: {
        nickname, question: report.question || null, filter: report.filter, error: report.error,
        insights: report.insights, map_stats: report.map_stats,
      } });
      report.id = saved.id;
    }
    return report;
  };

  // ---------- сохранённые игроки ----------

  App.savedPlayers = {
    list() { return api("/api/me/players"); },
    add(nick) { return api(`/api/me/players/${encodeURIComponent(nick)}`, { method: "PUT" }); },
    remove(nick) { return api(`/api/me/players/${encodeURIComponent(nick)}`, { method: "DELETE" }); },
  };

  /** Кнопка-звёздочка «Сохранить игрока» в шапке игрока. */
  App.bindSavePlayer = async function (root, nickname) {
    const btn = root.querySelector("[data-save-player]");
    if (!btn) return;
    const user = await App.authReady;
    let saved = false;
    const paint = () => {
      btn.classList.toggle("on", saved);
      btn.innerHTML = `${I.star} ${saved ? "Сохранён" : "Сохранить"}`;
      btn.title = saved ? "Убрать из сохранённых" : "Сохранить игрока в личный кабинет";
    };
    if (user) {
      try {
        const list = await App.savedPlayers.list();
        saved = list.some((p) => p.nickname.toLowerCase() === nickname.toLowerCase());
      } catch (e) { /* кнопка просто покажет «Сохранить» */ }
    }
    paint();
    btn.hidden = false;
    btn.addEventListener("click", async () => {
      if (!App.me) { location.href = App.loginUrl(); return; }
      btn.disabled = true;
      try {
        if (saved) await App.savedPlayers.remove(nickname); else await App.savedPlayers.add(nickname);
        saved = !saved;
        toast(saved ? "Игрок сохранён в личном кабинете" : "Игрок убран из сохранённых");
      } catch (e) { toast(friendlyError(e), true); }
      btn.disabled = false;
      paint();
    });
  };

  // ---------- окно ИИ-ассистента ----------

  const CHAT_KEY = "fa_ai_chat";

  App.initAssistant = function (getContext) {
    App.aiContext = getContext || (() => ({ nickname: nickFromPath() || App.lastNick(), filter: App.readFilters() }));

    const fab = document.createElement("button");
    fab.className = "ai-fab";
    fab.innerHTML = `${I.spark}<span class="lbl">ИИ-ассистент</span>`;

    const panel = document.createElement("section");
    panel.className = "ai-panel";
    panel.hidden = true;
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "ИИ-ассистент");
    panel.innerHTML = `
      <div class="ai-head">
        <span class="brand-mark">${I.logo}</span>
        <div class="t">ИИ-ассистент<small>Тренер по CS2 на основе вашей статистики</small></div>
        <button class="x" data-clear title="Очистить чат">⟲</button>
        <button class="x" data-close title="Закрыть">×</button>
      </div>
      <div class="ai-ctx">
        <input class="input" data-nick placeholder="Ник игрока">
        <span class="chip orange" data-filter></span>
      </div>
      <div class="ai-body"></div>
      <div class="ai-quick">
        <button data-q="Какие карты мне брать, а какие банить?">Карты</button>
        <button data-q="Как поднять K/D и ADR?">Как поднять K/D</button>
        <button data-q="Составь план тренировок на 10 матчей">План на 10 матчей</button>
        <button data-q="">Полный разбор</button>
      </div>
      <form class="ai-input">
        <textarea placeholder="Спросите про свою игру в CS2…" maxlength="500" rows="1"></textarea>
        <button class="btn btn-primary" type="submit" title="Отправить">${I.send}</button>
      </form>`;

    document.body.append(fab, panel);

    const body = panel.querySelector(".ai-body");
    const nickInput = panel.querySelector("[data-nick]");
    const chip = panel.querySelector("[data-filter]");
    const ta = panel.querySelector("textarea");
    const form = panel.querySelector("form");
    let busy = false;

    const loadChat = () => { try { return JSON.parse(sessionStorage.getItem(CHAT_KEY)) || []; } catch (e) { return []; } };
    const saveChat = (c) => sessionStorage.setItem(CHAT_KEY, JSON.stringify(c.slice(-30)));

    function bubble(item) {
      const div = document.createElement("div");
      if (item.role === "user") {
        div.className = "msg user";
        // свой текст пользователя не переводим, только готовые подсказки
        div.setAttribute("data-no-i18n", "");
        div.textContent = App.tExact ? App.tExact(item.text) : item.text;
      } else if (item.role === "bot") {
        const r = item.report;
        div.className = "msg bot" + (item.error || (r && r.error) ? " err" : "");
        if (item.refusal) {
          div.innerHTML = `<div class="md"><p>${esc(item.refusal)}</p></div>`;
        } else if (item.login) {
          div.innerHTML = `<div class="md"><p>Чтобы задать вопрос ИИ-тренеру, войдите в аккаунт: разборы сохраняются в личном кабинете и доступны только вам.</p></div>
            <div class="actions"><a class="btn btn-sm btn-primary" href="${App.loginUrl()}">${I.user} Войти или зарегистрироваться</a></div>`;
        } else if (item.error) {
          div.innerHTML = `<b>Не получилось.</b> ${esc(item.error)}`;
        } else if (!r) {
          div.innerHTML = `<span class="muted">Разбор недоступен.</span>`;
        } else if (r.error) {
          const ins = r.insights || {};
          const w = (ins.weaknesses || []).slice(0, 3).map((x) => `<li>${esc(x.label)}</li>`).join("");
          const s = (ins.strengths || []).slice(0, 2).map((x) => `<li>${esc(x.label)}</li>`).join("");
          div.innerHTML = `
            <div class="notice" style="margin-bottom:10px">${I.warn}<div><b>ИИ сейчас недоступен:</b> ${esc(r.error)}</div></div>
            <div class="md"><p>Пока показываю выводы по правилам для <b>${esc(r.nickname)}</b>:</p>
            ${s ? `<p><strong>Сильные стороны</strong></p><ul>${s}</ul>` : ""}
            ${w ? `<p><strong>Зоны роста</strong></p><ul>${w}</ul>` : ""}
            ${ins.maps && ins.maps.note ? `<p>${esc(App.prettyMaps(ins.maps.note))}</p>` : ""}</div>
            <div class="actions"><a class="btn btn-sm btn-primary" href="/ai?id=${r.id}">${I.open} Открыть инсайты</a></div>`;
        } else {
          div.innerHTML = `<div class="md fade" data-no-i18n>${App.md(App.prettyMaps(r.advice))}</div>
            <div class="actions"><a class="btn btn-sm btn-primary" href="/ai?id=${r.id}">${I.open} Открыть инсайты и рекомендации</a></div>`;
        }
      } else if (item.role === "typing") {
        div.className = "msg bot";
        div.innerHTML = `<span class="typing"><i></i><i></i><i></i></span> <span class="muted" style="font-size:13px">Анализирую матчи…</span>`;
      }
      return div;
    }

    function render() {
      const chat = loadChat();
      body.innerHTML = "";
      if (!chat.length) {
        body.innerHTML = `<div class="msg bot"><div class="md">
          <p>Привет! Я разберу статистику игрока и подскажу, над чем работать.</p>
          <p>Учитываю текущие фильтры страницы: число матчей, период и карту. Задайте вопрос или нажмите «Полный разбор».</p>
          <p class="muted" style="font-size:13px">Отвечаю только про CS2 и FACEIT: статистика, карты, матчи, тренировки.</p></div></div>`;
      }
      chat.forEach((c) => body.appendChild(bubble(c)));
      body.scrollTop = body.scrollHeight;
    }

    function refreshContext() {
      const ctx = App.aiContext();
      if (!nickInput.value || document.activeElement !== nickInput) nickInput.value = ctx.nickname || nickInput.value || "";
      chip.textContent = App.describeFilter(ctx.filter || {});
    }

    async function ask(q) {
      if (busy) return;
      const nick = nickInput.value.trim();
      if (!nick) { nickInput.focus(); toast("Укажите ник игрока", true); return; }
      const ctx = App.aiContext();
      busy = true;
      const chat = loadChat();
      chat.push({ role: "user", text: q || "Полный разбор моей игры" });
      saveChat(chat);
      render();
      const typing = bubble({ role: "typing" });
      body.appendChild(typing);
      body.scrollTop = body.scrollHeight;
      try {
        const r = await App.askAI(nick, q, ctx.filter || {});
        // в чате храним только то, что нужно для пузыря; полный разбор лежит в аккаунте
        const ins = r.insights || {};
        chat.push({ role: "bot", report: {
          id: r.id, nickname: r.nickname, advice: r.advice, error: r.error,
          insights: { strengths: (ins.strengths || []).slice(0, 2), weaknesses: (ins.weaknesses || []).slice(0, 3),
            maps: ins.maps ? { note: ins.maps.note } : null },
        } });
      } catch (e) {
        if (e.code === "auth_required") chat.push({ role: "bot", login: true });
        else if (App.isRefusal(e)) chat.push({ role: "bot", refusal: e.message });
        else chat.push({ role: "bot", error: friendlyError(e) });
      }
      saveChat(chat);
      busy = false;
      render();
    }

    App.openAssistant = (q) => {
      panel.hidden = false;
      refreshContext();
      render();
      if (q !== undefined) ask(q); else ta.focus();
    };

    fab.addEventListener("click", () => {
      if (panel.hidden) App.openAssistant(); else panel.hidden = true;
    });
    panel.querySelector("[data-close]").addEventListener("click", () => (panel.hidden = true));
    panel.querySelector("[data-clear]").addEventListener("click", () => { saveChat([]); render(); });
    panel.querySelectorAll(".ai-quick button").forEach((b) => b.addEventListener("click", () => ask(b.dataset.q)));
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = ta.value.trim();
      ta.value = "";
      ask(q);
    });
    ta.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") panel.hidden = true; });
  };

  // ---------- мягкие плашки для красных и зелёных значений ----------

  /** kind: good | bad | norm. */
  App.pill = (text, kind) => `<span class="pill ${kind || "norm"}">${text}</span>`;

  /** Плашка по сравнению с порогом: выше — зелёная, ниже — красная. */
  App.pillBy = (text, value, threshold, lowerIsBetter = false) => {
    if (!isNum(value) || !isNum(threshold) || value === threshold) return App.pill(text, "norm");
    const good = lowerIsBetter ? value < threshold : value > threshold;
    return App.pill(text, good ? "good" : "bad");
  };

  // ---------- подсказка для графиков ----------

  function attachTip(host) {
    let tip = host.querySelector(":scope > .tooltip");
    if (!tip) {
      tip = document.createElement("div");
      tip.className = "tooltip";
      host.appendChild(tip);
    }
    return {
      show(html, evt) {
        tip.innerHTML = html;
        tip.classList.add("show");
        const r = host.getBoundingClientRect();
        let x = evt.clientX - r.left + 14;
        let y = evt.clientY - r.top + 14;
        if (x + tip.offsetWidth > r.width) x = evt.clientX - r.left - tip.offsetWidth - 14;
        if (y + tip.offsetHeight > r.height) y = Math.max(0, evt.clientY - r.top - tip.offsetHeight - 10);
        tip.style.left = Math.max(0, x) + "px";
        tip.style.top = y + "px";
      },
      hide() { tip.classList.remove("show"); },
    };
  }

  const tipRow = (color, name, value) =>
    `<div class="r"><span class="dot" style="background:${color}"></span>${esc(name)}: <b>${esc(value)}</b></div>`;

  // ---------- пятиугольник (радар) ----------

  /** Основные показатели для пятиугольника и шкалы, на которые они кладутся. */
  App.RADAR_MAIN = [
    { key: "kd", label: "K/D", min: 0.5, max: 1.6, digits: 2 },
    { key: "adr", label: "ADR", min: 55, max: 110, digits: 1 },
    { key: "hs_percent", label: "HS%", min: 25, max: 75, digits: 1, suffix: "%" },
    { key: "win_rate", label: "Win rate", min: 20, max: 80, digits: 1, suffix: "%" },
    { key: "entry_win_rate", label: "Entry", min: 25, max: 75, digits: 1, suffix: "%" },
  ];

  /**
   * cfg: { axes: [{key,label,min,max,digits,suffix}], series: [{name,color,values,dashed}], size }
   */
  App.radar = function (host, cfg) {
    const axes = cfg.axes || App.RADAR_MAIN;
    const S = cfg.size || 320;
    const cx = S / 2, cy = S / 2 + 6, R = S / 2 - 58;
    const n = axes.length;
    const ang = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / n;
    const pt = (i, t) => [cx + Math.cos(ang(i)) * R * t, cy + Math.sin(ang(i)) * R * t];
    const norm = (a, v) => (isNum(v) ? Math.max(0.04, Math.min(1, (v - a.min) / (a.max - a.min))) : 0);
    const val = (a, v) => (isNum(v) ? fmt(v, a.digits ?? 2) + (a.suffix || "") : "—");

    let svg = `<svg viewBox="0 0 ${S} ${S + 12}" class="radar-svg">`;
    for (const t of [0.25, 0.5, 0.75, 1]) {
      const pts = axes.map((_, i) => pt(i, t).join(",")).join(" ");
      svg += `<polygon points="${pts}" fill="${t === 1 ? "rgba(255,255,255,.015)" : "none"}" stroke="#2a2a30" stroke-width="1"/>`;
    }
    axes.forEach((a, i) => {
      const [x, y] = pt(i, 1);
      svg += `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="#2a2a30" stroke-width="1"/>`;
      const [lx, ly] = pt(i, 1.2);
      const anchor = Math.abs(lx - cx) < 8 ? "middle" : lx > cx ? "start" : "end";
      const first = cfg.series[0];
      svg += `<text x="${lx}" y="${ly - 2}" text-anchor="${anchor}" class="radar-label">${esc(a.label)}</text>`;
      if (cfg.series.length === 1 || cfg.showValues) {
        svg += `<text x="${lx}" y="${ly + 13}" text-anchor="${anchor}" class="radar-val">${esc(val(a, first.values[a.key]))}</text>`;
      }
    });
    cfg.series.forEach((s) => {
      const pts = axes.map((a, i) => pt(i, norm(a, s.values[a.key])).join(",")).join(" ");
      svg += `<polygon points="${pts}" fill="${s.dashed ? "none" : s.color}" fill-opacity="${s.dashed ? 0 : 0.16}"
        stroke="${s.color}" stroke-width="${s.dashed ? 1.5 : 2}" ${s.dashed ? 'stroke-dasharray="5 4"' : ""} stroke-linejoin="round" opacity="${s.dashed ? 0.8 : 1}"/>`;
      if (!s.dashed) {
        axes.forEach((a, i) => {
          const [x, y] = pt(i, norm(a, s.values[a.key]));
          svg += `<circle cx="${x}" cy="${y}" r="3.5" fill="${s.color}" stroke="#0a0a0b" stroke-width="1.5"/>`;
        });
      }
    });
    // зоны наведения у каждой оси
    axes.forEach((a, i) => {
      const [x, y] = pt(i, 0.75);
      svg += `<circle cx="${x}" cy="${y}" r="${R * 0.45}" fill="transparent" data-ax="${i}" class="radar-hit"/>`;
    });
    svg += `</svg>`;
    host.classList.add("chart");
    host.innerHTML = svg + ((cfg.series.length > 1 || cfg.legend) && !cfg.noLegend
      ? App.legend(cfg.series.map((s) => [s.color, s.name, s.dashed])).replace('class="legend"', 'class="legend" style="justify-content:center;margin-top:6px"')
      : "");
    const tip = attachTip(host);
    host.querySelectorAll(".radar-hit").forEach((c) => {
      c.addEventListener("mousemove", (e) => {
        const a = axes[Number(c.dataset.ax)];
        tip.show(`<div class="t">${esc(a.label)}</div>` +
          cfg.series.map((s) => tipRow(s.color, s.name, val(a, s.values[a.key]))).join(""), e);
      });
      c.addEventListener("mouseleave", () => tip.hide());
    });
  };

  // ---------- столбчатая диаграмма (в том числе сгруппированная) ----------

  /**
   * cfg: { categories: [..], series: [{name,color,values}], format(v), height, max, min,
   *        tipTitle(i), colorFor(si, i, v) }
   */
  App.barChart = function (host, cfg) {
    const draw = () => {
      const W = Math.max(260, host.clientWidth || 500);
      const H = cfg.height || 220;
      const pl = 40, pr = 8, pt = 14, pb = 34;
      const cats = cfg.categories;
      const all = cfg.series.flatMap((s) => s.values.filter(isNum));
      if (!cats.length || !all.length) {
        host.innerHTML = `<div class="muted" style="padding:30px 0;text-align:center">Нет данных</div>`;
        return;
      }
      const y0 = cfg.min ?? Math.min(0, ...all);
      const y1 = cfg.max ?? (Math.max(...all) * 1.12 || 1);
      const y = (v) => pt + (1 - (v - y0) / (y1 - y0)) * (H - pt - pb);
      const f = cfg.format || ((v) => fmt(v, 1));
      const groupW = (W - pl - pr) / cats.length;
      const ns = cfg.series.length;
      const gap = 2;
      const barW = Math.max(4, Math.min(38, (groupW * 0.72 - gap * (ns - 1)) / ns));
      const inner = barW * ns + gap * (ns - 1);

      let svg = `<svg viewBox="0 0 ${W} ${H}" height="${H}">`;
      for (const t of ticks(y0, y1)) {
        svg += `<line class="grid-line" x1="${pl}" x2="${W - pr}" y1="${y(t)}" y2="${y(t)}"/>`;
        svg += `<text class="axis-text" x="${pl - 8}" y="${y(t) + 4}" text-anchor="end">${esc(f(t))}</text>`;
      }
      const step = Math.ceil(cats.length / Math.floor((W - pl) / 46));
      cats.forEach((c, i) => {
        const gx = pl + groupW * i + (groupW - inner) / 2;
        cfg.series.forEach((s, si) => {
          const v = s.values[i];
          if (!isNum(v)) return;
          const top = y(Math.max(v, y0)), base = y(Math.max(0, y0));
          const h = Math.max(2, base - top);
          const color = cfg.colorFor ? cfg.colorFor(si, i, v) : s.color;
          svg += `<path d="M${gx + si * (barW + gap)},${base}v${-h + 4}q0,-4 4,-4h${barW - 8}q4,0 4,4v${h - 4}z" fill="${color}"/>`;
        });
        if (i % step === 0) {
          svg += `<text class="axis-text" x="${pl + groupW * i + groupW / 2}" y="${H - pb + 16}" text-anchor="middle">${esc(c)}</text>`;
        }
        svg += `<rect x="${pl + groupW * i}" y="${pt}" width="${groupW}" height="${H - pt - pb + 20}" fill="transparent" data-i="${i}" class="bar-hit"/>`;
      });
      svg += `<line x1="${pl}" x2="${W - pr}" y1="${y(Math.max(0, y0))}" y2="${y(Math.max(0, y0))}" stroke="#3a3a42"/>`;
      svg += `</svg>`;
      host.classList.add("chart");
      host.innerHTML = svg;
      const tip = attachTip(host);
      host.querySelectorAll(".bar-hit").forEach((r) => {
        r.addEventListener("mousemove", (e) => {
          const i = Number(r.dataset.i);
          r.setAttribute("fill", "rgba(255,255,255,.035)");
          tip.show(`<div class="t">${cfg.tipTitle ? cfg.tipTitle(i) : esc(cats[i])}</div>` +
            cfg.series.map((s) => tipRow(s.color, s.name, isNum(s.values[i]) ? f(s.values[i]) : "—")).join(""), e);
        });
        r.addEventListener("mouseleave", () => { r.setAttribute("fill", "transparent"); tip.hide(); });
      });
    };
    draw();
    let tm;
    new ResizeObserver(() => { clearTimeout(tm); tm = setTimeout(draw, 80); }).observe(host);
  };

  /** Гистограмма: сколько матчей попало в каждый интервал значения. */
  App.histogram = function (host, cfg) {
    const all = cfg.series.flatMap((s) => s.values.filter(isNum));
    if (!all.length) { host.innerHTML = `<div class="muted" style="padding:30px 0;text-align:center">Нет данных</div>`; return; }
    const bin = cfg.bin;
    const lo = Math.floor(Math.min(...all) / bin) * bin;
    const hi = Math.min(Math.ceil((Math.max(...all) + 1e-9) / bin) * bin, lo + bin * (cfg.maxBins || 14));
    const nb = Math.max(1, Math.round((hi - lo) / bin));
    const label = (i) => fmt(lo + i * bin, cfg.digits ?? 1);
    const series = cfg.series.map((s) => {
      const counts = Array(nb).fill(0);
      const vals = s.values.filter(isNum);
      vals.forEach((v) => { counts[Math.min(nb - 1, Math.max(0, Math.floor((v - lo) / bin)))]++; });
      const values = cfg.percent ? counts.map((c) => (vals.length ? (c / vals.length) * 100 : 0)) : counts;
      return { name: s.name, color: s.color, values };
    });
    App.barChart(host, {
      categories: Array.from({ length: nb }, (_, i) => label(i)),
      series,
      height: cfg.height || 200,
      format: cfg.percent ? (v) => fmt(v, 0) + "%" : (v) => fmt(v, 0),
      tipTitle: (i) => `${esc(cfg.name || "")} ${label(i)} – ${fmt(lo + (i + 1) * bin, cfg.digits ?? 1)}`,
      colorFor: cfg.colorFor ? (si, i) => cfg.colorFor(si, lo + i * bin) : undefined,
    });
  };

  // ---------- кольцо и бублик ----------

  /** Кольцо с процентом: зелёное выше нормы, красное ниже. */
  App.ring = function (value, label, sub, level) {
    const r = 34, c = 2 * Math.PI * r;
    const v = isNum(value) ? Math.max(0, Math.min(100, value)) : 0;
    const color = level === "good" ? "var(--good)" : level === "bad" ? "var(--bad)" : "var(--orange)";
    return `<div class="ring" title="${esc(label)}">
      <div class="ring-g">
        <svg viewBox="0 0 84 84"><circle cx="42" cy="42" r="${r}" fill="none" stroke="#24242a" stroke-width="7"/>
          <circle cx="42" cy="42" r="${r}" fill="none" stroke="${color}" stroke-width="7" stroke-linecap="round"
            stroke-dasharray="${(c * v) / 100} ${c}" transform="rotate(-90 42 42)"/></svg>
        <span>${isNum(value) ? fmt(value, 0) + "%" : "—"}</span>
      </div>
      <div class="ring-l">${esc(label)}</div>
      ${sub ? `<div class="ring-s">${sub}</div>` : ""}
    </div>`;
  };

  /** Бублик: segments [{label, value, color}], center — подпись в центре. */
  App.donut = function (host, segments, center) {
    const total = segments.reduce((a, s) => a + (s.value || 0), 0);
    const r = 60, c = 2 * Math.PI * r;
    let off = 0;
    let svg = `<svg viewBox="0 0 160 160" class="donut-svg"><circle cx="80" cy="80" r="${r}" fill="none" stroke="#1f1f24" stroke-width="18"/>`;
    segments.forEach((s, i) => {
      const len = total ? (s.value / total) * c : 0;
      if (len > 0) {
        svg += `<circle cx="80" cy="80" r="${r}" fill="none" stroke="${s.color}" stroke-width="18" data-i="${i}"
          stroke-dasharray="${Math.max(0, len - 2)} ${c}" stroke-dashoffset="${-off}" transform="rotate(-90 80 80)" class="donut-seg"/>`;
      }
      off += len;
    });
    svg += `</svg>`;
    host.classList.add("chart", "donut");
    host.innerHTML = `<div class="donut-wrap">${svg}<div class="donut-c">${center || ""}</div></div>
      <div class="legend" style="justify-content:center;margin-top:10px">${segments.map((s) =>
        `<span><i style="background:${s.color}"></i>${esc(s.label)} · <b style="color:var(--text)">${fmt(s.value, 0)}</b></span>`).join("")}</div>`;
    const tip = attachTip(host);
    host.querySelectorAll(".donut-seg").forEach((el) => {
      el.addEventListener("mousemove", (e) => {
        const s = segments[Number(el.dataset.i)];
        tip.show(tipRow(s.color, s.label, `${fmt(s.value, 0)} (${fmt((s.value / total) * 100, 0)}%)`), e);
      });
      el.addEventListener("mouseleave", () => tip.hide());
    });
  };

  // ---------- общая шапка игрока ----------

  App.playerHero = function (p, subtitle) {
    const faceitUrl = `https://www.faceit.com/ru/players/${encodeURIComponent(p.nickname)}`;
    return `
      <section class="hero-player">
        <div class="avatar">${initials(p.nickname)}</div>
        <div class="info">
          ${subtitle ? `<div class="eyebrow">${esc(subtitle)}</div>` : ""}
          <h1>${esc(p.nickname)} ${levelBadge(p.skill_level)}</h1>
          <div class="hero-meta">
            ${p.country ? `<span>Страна: <b>${esc(String(p.country).toUpperCase())}</b></span>` : ""}
            <span>Матчей в базе: <b>${fmt(p.matches_in_db, 0)}</b></span>
            <span>С <b>${fmtDate(p.first_match_at)}</b> по <b>${fmtDate(p.last_match_at)}</b></span>
            <span>Обновлено: <b>${esc(timeAgo(p.last_synced_at))}</b></span>
          </div>
        </div>
        <div class="elo-big"><div class="v">${fmt(p.current_elo, 0)}</div><div class="l">ELO</div></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-sm" data-sync>${I.refresh} Обновить</button>
          <button class="btn btn-sm star-btn" data-save-player hidden>${I.star} Сохранить</button>
          <a class="btn btn-sm btn-ghost" href="${faceitUrl}" target="_blank" rel="noopener">${I.open} FACEIT</a>
        </div>
      </section>`;
  };

  /** Кнопка «Обновить»: загружает новые матчи и перезагружает данные. */
  App.bindSync = function (root, nickname, after) {
    App.bindSavePlayer(root, nickname);
    const btn = root.querySelector("[data-sync]");
    if (!btn) return;
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.innerHTML = `${I.refresh} Загружаем…`;
      try {
        const r = await api(`/api/players/${encodeURIComponent(nickname)}/sync?force=true`, { method: "POST" });
        const n = r && (r.imported ?? r.new_matches ?? r.matches_imported);
        if (r && r.skipped_recent_sync) toast("Данные уже свежие, обновить можно раз в 2 минуты");
        else toast(isNum(n) ? `Готово, новых матчей: ${n}` : "Данные обновлены");
        after && after();
      } catch (e) {
        toast(friendlyError(e), true);
        btn.disabled = false;
        btn.innerHTML = `${I.refresh} Обновить`;
      }
    });
  };

  /** Оценка показателя относительно нормы уровня. */
  App.benchTag = function (bench, key, value) {
    const b = bench && bench.metrics && bench.metrics[key];
    if (!b || !isNum(value)) return "";
    if (value > b.p75) return `<span class="tag good">▲ выше нормы</span>`;
    if (value < b.p25) return `<span class="tag bad">▼ ниже нормы</span>`;
    return `<span class="tag norm">в норме</span>`;
  };

  // ---------- названия показателей ----------

  App.METRICS = {
    matches: ["Матчей", 0], rounds: ["Раундов", 0], wins: ["Побед", 0], losses: ["Поражений", 0],
    win_rate: ["Win rate", 1, "%"], kd: ["K/D", 2], kr: ["K/R", 2], adr: ["ADR", 1],
    hs_percent: ["HS%", 1, "%"], kills_per_match: ["Убийств за матч", 1],
    deaths_per_round: ["Смертей за раунд", 2], assists_per_round: ["Ассистов за раунд", 2],
    mvps_per_match: ["MVP за матч", 2], multikills_per_round: ["Мультикиллы за раунд", 3],
    entry_rate: ["Частота entry", 3], entry_win_rate: ["Успешность entry", 1, "%"],
    first_kills_per_round: ["Первых убийств за раунд", 3],
    clutch_1v1_win_rate: ["Клатчи 1v1", 1, "%"], clutch_1v2_win_rate: ["Клатчи 1v2", 1, "%"],
    utility_per_match: ["Гранат за матч", 1], utility_damage_per_match: ["Урон гранатами за матч", 0],
    utility_success_rate: ["Успешность гранат", 1, "%"], flashes_per_match: ["Флешек за матч", 1],
    flash_success_rate: ["Успешность флешек", 1, "%"], enemies_flashed_per_match: ["Ослеплено за матч", 1],
    sniper_kills_per_round: ["AWP-убийств за раунд", 3], sniper_kill_share: ["Доля AWP-убийств", 1, "%"],
    pistol_kills_per_round: ["Убийств с пистолетов за раунд", 3],
  };

  // ---------- тренировки на Cybershoke ----------

  const TRAIN_ICONS = {
    duels: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3"><circle cx="32" cy="32" r="20"/><circle cx="32" cy="32" r="9"/><path d="M32 4v14M32 46v14M4 32h14M46 32h14"/></svg>',
    pistols: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"><path d="M8 20h44v10H30l-4 4v4l-4 12H12l4-14-8-6V20Z"/><path d="M26 34h8"/><path d="M52 20v-4H40"/></svg>',
    utility: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"><rect x="20" y="22" width="24" height="34" rx="10"/><path d="M26 22v-8h12v8M38 14l10-6M44 30h6"/></svg>',
    clutch: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"><path d="M32 6 52 14v16c0 13-9 22-20 28C21 52 12 43 12 30V14L32 6Z"/><path d="M32 22v12l7 5"/></svg>',
    entry: '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M38 8h14v48H38"/><path d="M8 32h30M28 20l12 12-12 12"/></svg>',
  };
  App.trainIcons = TRAIN_ICONS;
  const KIND_LABEL = { mode: "Режим Cybershoke", workshop: "Карта мастерской", guide: "Гайд на сайте" };

  /** Текст из каталога на текущем языке ({ru, en} или строка). */
  App.tr = (v) => (v && typeof v === "object" ? v[App.lang] || v.ru : v || "");

  function trainCover(item, category) {
    const img = item.image ? `<img src="${esc(item.image)}" alt="" loading="lazy">` : `<span class="ic">${TRAIN_ICONS[category] || ""}</span>`;
    return `<div class="train-cover c-${esc(category)}${item.image ? " has-img" : ""}">${img}
      <span class="kind">${esc(KIND_LABEL[item.kind] || "")}</span>
      <span class="name" data-no-i18n>${esc(App.tr(item.title))}</span></div>`;
  }

  function trainCard(item, category) {
    const safe = item.url && /^(https?:\/\/|\/(?!\/))/.test(item.url);
    const external = safe && /^https?:/.test(item.url);
    const body = `${trainCover(item, category)}
      <div class="train-body">
        <p data-no-i18n>${esc(App.tr(item.description))}</p>
        ${item.url ? `<span class="go">${external ? "Открыть" : "Перейти"} ${I.open}</span>` : '<span class="tag norm">ссылка скоро</span>'}
      </div>`;
    return safe
      ? `<a class="train-card" href="${esc(item.url)}"${external ? ' target="_blank" rel="noopener"' : ""}>${body}</a>`
      : `<div class="train-card soon">${body}</div>`;
  }

  /** Карточки категории: из свежего каталога, если он загружен (старые разборы хранят копию). */
  function trainItems(f) {
    const c = App.trainingCatalog;
    return c ? c.items.filter((i) => i.category === f.category) : f.items || [];
  }

  /** Блок «Что тренировать на Cybershoke» по training из /insights. */
  /**
   * Блок «Что тренировать на Cybershoke».
   * opts.warmup — разминка в DM от ИИ; opts.onlyAI — показывать только категории, выбранные ИИ
   * (ответ на конкретный вопрос).
   */
  App.trainingBlock = function (training, aiTraining, opts) {
    opts = opts || {};
    const catalog = App.trainingCatalog;
    const ai = {};
    (aiTraining || []).forEach((t) => { (ai[t.category] = ai[t.category] || []).push(t); });
    let focuses = (training && training.focuses) || [];
    if (opts.onlyAI) focuses = focuses.filter((f) => ai[f.category]);
    // ИИ выбрал категорию, которую правила не отметили: берём её из каталога
    Object.keys(ai).forEach((cat) => {
      if (focuses.some((f) => f.category === cat) || !catalog || !catalog.categories[cat]) return;
      focuses = focuses.concat([{ category: cat, relative: true, reasons: [], aiOnly: true,
        title: catalog.categories[cat].title, goal: catalog.categories[cat].goal }]);
    });
    const dm = catalog && catalog.items.find((i) => i.id === "dm");
    const warm = opts.warmup && opts.warmup.focus && dm ? `
        <div class="train-focus warmup">
          <div class="train-focus-head"><h3><span class="train-dot c-duels"></span>Разминка перед игрой</h3><span class="tag orange">основа</span></div>
          <div class="warm-row">${trainCard(dm, "duels")}
            <div class="warm-text"><span class="tag orange">${esc(opts.warmup.minutes)} мин</span>
              <p data-no-i18n>${esc(opts.warmup.focus)}</p></div></div>
        </div>` : "";
    if (!focuses.length && !warm) return "";
    return `<div class="card train">
      <div class="card-head"><h2>${I.target} Что тренировать на Cybershoke</h2></div>
      <div class="stack" style="gap:18px">${warm}
      ${focuses.map((f) => `
        <div class="train-focus">
          <div class="train-focus-head">
            <h3><span class="train-dot c-${esc(f.category)}"></span><span data-no-i18n>${esc(App.tr(f.title))}</span></h3>
            ${f.aiOnly ? '<span class="tag orange">совет ИИ</span>' : f.relative ? '<span class="tag norm">относительно слабее</span>' : '<span class="tag bad">ниже нормы</span>'}
            ${(f.reasons || []).map((r) => `<span class="tag norm">${esc(App.metricLabel(r.metric))}: ${esc(App.metricValue(r.metric, r.value))} · норма от ${esc(App.metricValue(r.metric, r.p25))}</span>`).join("")}
          </div>
          <p class="sub" style="margin:6px 0 12px;font-size:14px" data-no-i18n>${esc(App.tr(f.goal))}</p>
          ${(ai[f.category] || []).map((t) => `<div class="train-ai"><span class="tag orange">${esc(t.minutes)} мин</span><span data-no-i18n>${esc(t.focus)}</span></div>`).join("")}
          <div class="train-grid">${trainItems(f).map((i) => trainCard(i, f.category)).join("")}</div>
          ${(f.nade_maps || []).length ? `<div class="filter-chips" style="margin-top:12px">
            <span class="muted" style="font-size:13px">Раскидки для твоих карт:</span>
            ${f.nade_maps.map((m) => `<a class="tag orange" href="${esc(m.url)}" target="_blank" rel="noopener">${esc(mapName(m.map))}${m.matches ? ` · ${m.matches}` : ""} ${I.open}</a>`).join("")}</div>` : ""}
        </div>`).join("")}
      </div></div>`;
  };

  App.metricLabel = (k) => (App.METRICS[k] || [k])[0];
  App.metricValue = (k, v) => {
    const m = App.METRICS[k] || [k, 2];
    if (!isNum(v)) return "—";
    return fmt(v, m[1]) + (m[2] || "");
  };
})();
