(function () {
  const { esc, fmt, pct, fmtDate, mapName, api, isNum, icons: I } = App;
  const nick = App.nickFromPath();
  App.renderHeader("player");
  App.initAssistant();

  const root = document.getElementById("app");
  let filters = App.readFilters();
  let profile = null;
  let bench = null;
  let allMaps = [];

  async function boot() {
    root.innerHTML = App.loading();
    try {
      profile = await api(`/api/players/${encodeURIComponent(nick)}`);
    } catch (e) {
      root.innerHTML = App.errorState(e, boot);
      return;
    }
    document.title = `${profile.nickname} · Дашборд · FaceitStats`;
    App.setLastNick(profile.nickname);
    [bench, allMaps] = await Promise.all([
      api(`/api/benchmarks/${profile.skill_level || 10}`).catch(() => null),
      api(`/api/players/${encodeURIComponent(nick)}/maps`).catch(() => []),
    ]);

    root.innerHTML = `
      ${App.playerHero(profile, "Дашборд игрока")}
      <div id="filters"></div>
      <div id="content"></div>`;
    App.bindSync(root, nick, boot);
    App.filterBar(document.getElementById("filters"), filters, {
      maps: allMaps.map((m) => m.map),
      onChange: (f) => { filters = f; App.writeFilters(f); load(); },
    });
    load();
  }

  let seq = 0;
  async function load() {
    const my = ++seq;
    const content = document.getElementById("content");
    content.style.opacity = ".5";
    const q = App.filterQuery(filters);
    const base = `/api/players/${encodeURIComponent(nick)}`;
    try {
      const [stats, maps, matches] = await Promise.all([
        api(`${base}/stats${q}`), api(`${base}/maps${q}`), api(`${base}/matches${q}`),
      ]);
      if (my !== seq) return;
      render(content, stats, maps, matches);
    } catch (e) {
      if (my !== seq) return;
      content.innerHTML = App.errorState(e, load);
    }
    content.style.opacity = "";
  }

  function kpi(label, value, sub) {
    return `<div class="kpi"><div class="l">${label}</div><div class="v">${value}</div><div class="s">${sub || ""}</div></div>`;
  }

  function streaks(matches) {
    // matches: от новых к старым
    let cur = 0, curType = null;
    for (const m of matches) {
      if (m.win == null) break;
      if (curType === null) curType = m.win;
      if (m.win !== curType) break;
      cur++;
    }
    let best = 0, run = 0;
    for (const m of matches) { run = m.win ? run + 1 : 0; best = Math.max(best, run); }
    return { cur, curType, best };
  }

  function render(host, s, maps, matches) {
    if (!s.matches) {
      host.innerHTML = `<div class="state"><h3>Нет матчей по этому фильтру</h3><p>Попробуйте другой период или карту.</p></div>`;
      return;
    }
    const chrono = matches.slice().reverse();
    const st = streaks(matches);
    const last10 = matches.slice(0, 10);
    const w10 = last10.filter((m) => m.win).length;
    const bm = (bench && bench.metrics) || {};
    const b = (k) => App.benchTag(bench, k, s[k]);
    const lvl = (k, v) => {
      const x = bm[k];
      if (!x || !isNum(v)) return "";
      return v > x.p75 ? "good" : v < x.p25 ? "bad" : "";
    };
    const q = App.filterQuery(filters);
    const P = `/player/${encodeURIComponent(nick)}`;

    host.innerHTML = `
      <div class="grid grid-6">
        ${kpi("Матчи", fmt(s.matches, 0), `${App.pill(s.wins + " W", "good")} ${App.pill(s.losses + " L", "bad")}`)}
        ${kpi("Win rate", pct(s.win_rate), b("win_rate"))}
        ${kpi("K/D", fmt(s.kd), b("kd"))}
        ${kpi("ADR", fmt(s.adr, 1), b("adr"))}
        ${kpi("HS%", pct(s.hs_percent), b("hs_percent"))}
        ${kpi("K/R", fmt(s.kr), b("kr"))}
      </div>

      <div class="grid grid-3 section">
        <div class="card">
          <div class="card-head"><h2>Профиль игрока</h2><span class="hint">пунктир — норма уровня</span></div>
          <div id="ch-radar"></div>
        </div>
        <div class="card span-2">
          <div class="card-head"><h2>Форма: K/D по матчам</h2>
            ${App.legend([["#ff5500", "Среднее за 5 матчей"], ["#ff5500", "За матч", true]])}</div>
          <div class="chart" id="ch-kd"></div>
          <div style="margin-top:12px" class="strip">${chrono.slice(-60).map((m) =>
            `<i class="${m.win ? "w" : "l"}" title="${esc(fmtDate(m.finished_at))} · ${esc(mapName(m.map))} · ${m.player_score}:${m.opponent_score}"></i>`).join("")}</div>
        </div>
      </div>

      <div class="grid grid-3 section">
        <div class="card span-2">
          <div class="card-head"><h2>ADR по матчам</h2>
            ${App.legend([["#ff5500", "Среднее за 5 матчей"], ["#ff5500", "За матч", true]])}</div>
          <div class="chart" id="ch-adr"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Победы и поражения</h2></div>
          <div id="ch-wl"></div>
          <div class="mini-stats" style="margin-top:14px">
            <div><div class="l">Серия</div><div class="v">${st.cur ? App.pill(st.cur + (st.curType ? " W" : " L"), st.curType ? "good" : "bad") : "—"}</div></div>
            <div><div class="l">Лучшая серия</div><div class="v">${App.pill(st.best + " W", "good")}</div></div>
            <div><div class="l">Последние 10</div><div class="v">${App.pillBy(`${w10}–${last10.length - w10}`, w10, last10.length / 2)}</div></div>
          </div>
        </div>
      </div>

      <div class="grid grid-3 section">
        <div class="card">
          <div class="card-head"><h2>Распределение K/D</h2><span class="hint">матчей</span></div>
          <div id="ch-kd-hist"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Распределение ADR</h2><span class="hint">матчей</span></div>
          <div id="ch-adr-hist"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Мультикиллы</h2><span class="hint">${fmt(s.multikills_per_round, 3)} за раунд</span></div>
          <div id="ch-mk"></div>
        </div>
      </div>

      <div class="grid grid-3 section">
        <div class="card span-2">
          <div class="card-head"><h2>Win rate по картам</h2><a class="btn btn-sm" href="${P}/maps${q}">Все карты →</a></div>
          <div id="ch-maps"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Чем убивает</h2></div>
          <div id="ch-weapons"></div>
        </div>
      </div>

      <div class="card section">
        <div class="card-head"><h2>Entry, клатчи и гранаты</h2><span class="hint">цвет — сравнение с нормой уровня</span></div>
        <div class="rings">
          ${App.ring(s.entry_win_rate, "Успешность entry", `${fmt(s.entry_wins, 0)} из ${fmt(s.entry_count, 0)}`, lvl("entry_win_rate", s.entry_win_rate))}
          ${App.ring(s.clutch_1v1_win_rate, "Клатчи 1v1", `${fmt(s.clutch_1v1?.wins, 0)} из ${fmt(s.clutch_1v1?.count, 0)}`, lvl("clutch_1v1_win_rate", s.clutch_1v1_win_rate))}
          ${App.ring(s.clutch_1v2_win_rate, "Клатчи 1v2", `${fmt(s.clutch_1v2?.wins, 0)} из ${fmt(s.clutch_1v2?.count, 0)}`, lvl("clutch_1v2_win_rate", s.clutch_1v2_win_rate))}
          ${App.ring(s.flash_success_rate, "Успешные флешки", "", lvl("flash_success_rate", s.flash_success_rate))}
          ${App.ring(s.utility_success_rate, "Успешные гранаты", "", lvl("utility_success_rate", s.utility_success_rate))}
          ${App.ring(s.hs_percent, "Хедшоты", "", lvl("hs_percent", s.hs_percent))}
        </div>
        <div class="mini-stats" style="margin-top:18px">
          <div><div class="l">Entry за раунд</div><div class="v">${fmt(s.entry_rate, 2)}</div></div>
          <div><div class="l">Первые убийства / раунд</div><div class="v">${fmt(s.first_kills_per_round, 2)}</div></div>
          <div><div class="l">Урон гранат / раунд</div><div class="v">${fmt(s.utility_damage_per_round, 1)}</div></div>
          <div><div class="l">Флешек / раунд</div><div class="v">${fmt(s.flashes_per_round, 2)}</div></div>
          <div><div class="l">Ослеплено / раунд</div><div class="v">${fmt(s.enemies_flashed_per_round, 2)}</div></div>
          <div><div class="l">Убийств за матч</div><div class="v">${fmt(s.kills_per_match, 1)}</div></div>
        </div>
      </div>

      <div class="section" style="display:flex;gap:10px;flex-wrap:wrap">
        <a class="btn" href="${P}/matches${q}">${I.list} Все матчи</a>
        <a class="btn" href="${P}/maps${q}">${I.chart} Карты</a>
        <a class="btn" href="${P}/insights${q}">${I.target} Сильные и слабые стороны</a>
        <button class="btn btn-primary" data-ai>${I.spark} Разбор от ИИ</button>
      </div>
    `;

    host.querySelector("[data-ai]").addEventListener("click", () => App.openAssistant(""));

    // пятиугольник: игрок против нормы уровня
    const normVals = {};
    for (const a of App.RADAR_MAIN) normVals[a.key] = bm[a.key] ? bm[a.key].avg : null;
    App.radar(document.getElementById("ch-radar"), {
      series: [
        { name: profile.nickname, color: "#ff5500", values: s },
        { name: "Норма уровня", color: "#a8a8b3", values: normVals, dashed: true },
      ],
      showValues: true,
    });

    const labels = chrono.map((m) => fmtDate(m.finished_at));
    const tip = (i) => {
      const m = chrono[i];
      return `${esc(fmtDate(m.finished_at, true))} · ${esc(mapName(m.map))} · ${App.pill(`${m.player_score}:${m.opponent_score}`, m.win ? "good" : "bad")}`;
    };
    const kd = chrono.map((m) => m.kd);
    App.lineChart(document.getElementById("ch-kd"), {
      labels, tipTitle: tip, ref: 1, refLabel: "K/D = 1", height: 210,
      series: [
        { name: "K/D", color: "#ff5500", values: kd, width: 1.5, opacity: 0.35, dots: true, dotColor: (i) => (chrono[i].win ? "#3ddc84" : "#ff4d5e") },
        { name: "Среднее за 5", color: "#ff5500", values: App.rolling(kd), width: 2.5 },
      ],
    });
    const adr = chrono.map((m) => m.adr);
    App.lineChart(document.getElementById("ch-adr"), {
      labels, tipTitle: tip, ref: bm.adr ? bm.adr.avg : null, refLabel: "норма уровня",
      format: (v) => fmt(v, 1), height: 210,
      series: [
        { name: "ADR", color: "#ff5500", values: adr, width: 1.5, opacity: 0.35, dots: true },
        { name: "Среднее за 5", color: "#ff5500", values: App.rolling(adr), width: 2.5 },
      ],
    });

    App.donut(document.getElementById("ch-wl"), [
      { label: "Победы", value: s.wins, color: "#3ddc84" },
      { label: "Поражения", value: s.losses, color: "#ff4d5e" },
    ], `<div><b>${pct(s.win_rate, 0)}</b><small>win rate</small></div>`);

    App.histogram(document.getElementById("ch-kd-hist"), {
      name: "K/D", bin: 0.25, digits: 2, height: 190,
      series: [{ name: "Матчей", color: "#ff5500", values: kd }],
      colorFor: (si, start) => (start >= 1 ? "#ff5500" : "#7a3413"),
    });
    App.histogram(document.getElementById("ch-adr-hist"), {
      name: "ADR", bin: 15, digits: 0, height: 190,
      series: [{ name: "Матчей", color: "#ff5500", values: adr }],
      colorFor: (si, start) => (bm.adr && start + 15 <= bm.adr.avg ? "#7a3413" : "#ff5500"),
    });

    const mk = s.multikills || {};
    App.barChart(document.getElementById("ch-mk"), {
      categories: ["2K", "3K", "4K", "5K"], height: 190,
      series: [{ name: "Раундов", color: "#ff5500", values: ["2k", "3k", "4k", "5k"].map((k) => mk[k] || 0) }],
      format: (v) => fmt(v, 0),
    });

    const mapsSorted = maps.slice().sort((a, b2) => b2.matches - a.matches);
    App.barChart(document.getElementById("ch-maps"), {
      categories: mapsSorted.map((m) => mapName(m.map)), height: 230, min: 0, max: 100,
      series: [{ name: "Win rate", color: "#ff5500", values: mapsSorted.map((m) => m.win_rate) }],
      format: (v) => fmt(v, 0) + "%",
      colorFor: (si, i, v) => (v >= 50 ? "#3ddc84" : "#ff4d5e"),
      tipTitle: (i) => { const m = mapsSorted[i]; return `${esc(mapName(m.map))} · ${m.matches} матчей · ${m.wins}W ${m.losses}L · K/D ${fmt(m.kd)}`; },
    });

    const other = Math.max(0, (s.kills || 0) - (s.sniper_kills || 0) - (s.pistol_kills || 0) - (s.knife_kills || 0) - (s.zeus_kills || 0));
    App.donut(document.getElementById("ch-weapons"), [
      { label: "Винтовки и др.", value: other, color: "#ff5500" },
      { label: "AWP", value: s.sniper_kills || 0, color: "#4fa8ff" },
      { label: "Пистолеты", value: s.pistol_kills || 0, color: "#ffc233" },
      { label: "Нож и Zeus", value: (s.knife_kills || 0) + (s.zeus_kills || 0), color: "#a8a8b3" },
    ], `<div><b>${fmt(s.kills, 0)}</b><small>убийств</small></div>`);
  }

  boot();
})();
