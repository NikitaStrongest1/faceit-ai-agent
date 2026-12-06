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
    const b = (k) => App.benchTag(bench, k, s[k]);
    const normOf = (k) => bench && bench.metrics[k] ? `норма ${fmt(bench.metrics[k].avg, 2)}` : "";

    const mk = s.multikills || {};
    const mkMax = Math.max(1, ...["2k", "3k", "4k", "5k"].map((k) => mk[k] || 0));

    const ranked = maps.filter((m) => m.matches >= 3 && isNum(m.win_rate));
    const best = ranked.length > 1 ? ranked.reduce((a, c) => (c.win_rate > a.win_rate ? c : a)) : null;
    const worst = ranked.length > 1 ? ranked.reduce((a, c) => (c.win_rate < a.win_rate ? c : a)) : null;

    host.innerHTML = `
      <div class="grid grid-6">
        ${kpi("Матчи", fmt(s.matches, 0), `<span class="tag good">${s.wins} W</span><span class="tag bad">${s.losses} L</span>`)}
        ${kpi("Win rate", pct(s.win_rate), b("win_rate") || normOf("win_rate"))}
        ${kpi("K/D", fmt(s.kd), b("kd") + `<span class="muted">${normOf("kd")}</span>`)}
        ${kpi("ADR", fmt(s.adr, 1), b("adr") + `<span class="muted">${normOf("adr")}</span>`)}
        ${kpi("HS%", pct(s.hs_percent), b("hs_percent"))}
        ${kpi("K/R", fmt(s.kr), b("kr"))}
      </div>

      <div class="grid grid-3 section">
        <div class="card span-2">
          <div class="card-head"><h2>Форма: K/D по матчам</h2>
            ${App.legend([["#ff5500", "Среднее за 5 матчей"], ["#ff5500", "За матч", true]])}</div>
          <div class="chart" id="ch-kd"></div>
          <div style="margin-top:14px">
            <div class="hint muted" style="font-size:12px;margin-bottom:6px">Результаты, от старых к новым (последние ${Math.min(60, chrono.length)})</div>
            <div class="strip">${chrono.slice(-60).map((m) =>
              `<i class="${m.win ? "w" : "l"}" title="${esc(fmtDate(m.finished_at))} · ${esc(mapName(m.map))} · ${m.player_score}:${m.opponent_score}"></i>`).join("")}</div>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Итоги</h2></div>
          <dl class="stat-list">
            <dt>Текущая серия</dt><dd>${st.cur ? `<span class="tag ${st.curType ? "good" : "bad"}">${st.cur} ${st.curType ? "побед" : "поражений"}</span>` : "—"}</dd>
            <dt>Лучшая серия побед</dt><dd>${st.best}</dd>
            <dt>Последние 10</dt><dd>${w10} W · ${last10.length - w10} L</dd>
            <dt>Убийств за матч</dt><dd>${fmt(s.kills_per_match, 1)}</dd>
            <dt>K / D / A</dt><dd>${fmt(s.kills, 0)} / ${fmt(s.deaths, 0)} / ${fmt(s.assists, 0)}</dd>
            <dt>MVP за матч</dt><dd>${fmt(s.mvps_per_match)}</dd>
            <dt>Раундов</dt><dd>${fmt(s.rounds, 0)}</dd>
            <dt>Период</dt><dd style="font-weight:600">${fmtDate(s.first_match_at)} — ${fmtDate(s.last_match_at)}</dd>
          </dl>
        </div>
      </div>

      <div class="grid grid-3 section">
        <div class="card span-2">
          <div class="card-head"><h2>ADR по матчам</h2>
            ${App.legend([["#ff5500", "Среднее за 5 матчей"], ["#ff5500", "За матч", true]])}</div>
          <div class="chart" id="ch-adr"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Мультикиллы</h2><span class="hint">${fmt(s.multikills_per_round, 3)} за раунд</span></div>
          ${["2k", "3k", "4k", "5k"].map((k) => `
            <div class="bar-row"><span class="name">${k.toUpperCase()}</span>
              <div class="bar"><i style="width:${((mk[k] || 0) / mkMax) * 100}%"></i></div>
              <span class="val">${fmt(mk[k] || 0, 0)}</span></div>`).join("")}
        </div>
      </div>

      <section class="section">
        <div class="card-head"><h2>Карты</h2><span class="hint muted">лучшая и худшая — среди карт с 3+ матчами</span></div>
        <div class="map-grid">
          ${maps.map((m) => `
            <div class="map-card ${m === best ? "best" : ""} ${m === worst ? "worst" : ""}">
              ${m === best ? '<span class="tag good badge">лучшая</span>' : ""}
              ${m === worst ? '<span class="tag bad badge">худшая</span>' : ""}
              <div class="mn">${esc(mapName(m.map))}</div>
              <div class="mm">${m.matches} матчей · ${m.wins}W ${m.losses}L</div>
              <div class="wr">${pct(m.win_rate)}</div>
              <div class="bar"><i style="width:${m.win_rate || 0}%"></i></div>
              <div class="row3"><span>K/D<b>${fmt(m.kd)}</b></span><span>ADR<b>${fmt(m.adr, 1)}</b></span><span>HS<b>${pct(m.hs_percent, 0)}</b></span></div>
            </div>`).join("")}
        </div>
      </section>

      <div class="grid grid-3 section">
        <div class="card">
          <div class="card-head"><h2>Entry и клатчи</h2></div>
          <dl class="stat-list">
            <dt>Попыток entry за раунд</dt><dd>${fmt(s.entry_rate, 3)} ${b("entry_rate")}</dd>
            <dt>Успешность entry</dt><dd>${pct(s.entry_win_rate)} ${b("entry_win_rate")}</dd>
            <dt>Первых убийств за раунд</dt><dd>${fmt(s.first_kills_per_round, 3)}</dd>
            <dt>Клатчи 1v1</dt><dd>${fmt(s.clutch_1v1?.wins, 0)}/${fmt(s.clutch_1v1?.count, 0)} · ${pct(s.clutch_1v1_win_rate, 0)}</dd>
            <dt>Клатчи 1v2</dt><dd>${fmt(s.clutch_1v2?.wins, 0)}/${fmt(s.clutch_1v2?.count, 0)} · ${pct(s.clutch_1v2_win_rate, 0)}</dd>
            <dt>Убийств в клатчах</dt><dd>${fmt(s.clutch_kills, 0)}</dd>
          </dl>
        </div>
        <div class="card">
          <div class="card-head"><h2>Гранаты и флешки</h2></div>
          <dl class="stat-list">
            <dt>Гранат за раунд</dt><dd>${fmt(s.utility_per_round, 3)} ${b("utility_per_round")}</dd>
            <dt>Урон гранатами за раунд</dt><dd>${fmt(s.utility_damage_per_round)} ${b("utility_damage_per_round")}</dd>
            <dt>Успешность гранат</dt><dd>${pct(s.utility_success_rate)}</dd>
            <dt>Флешек за раунд</dt><dd>${fmt(s.flashes_per_round, 3)} ${b("flashes_per_round")}</dd>
            <dt>Успешность флешек</dt><dd>${pct(s.flash_success_rate)}</dd>
            <dt>Ослеплено врагов за раунд</dt><dd>${fmt(s.enemies_flashed_per_round, 3)}</dd>
          </dl>
        </div>
        <div class="card">
          <div class="card-head"><h2>Оружие</h2></div>
          <dl class="stat-list">
            <dt>Убийств с AWP</dt><dd>${fmt(s.sniper_kills, 0)}</dd>
            <dt>Доля AWP-убийств</dt><dd>${pct(s.sniper_kill_share)}</dd>
            <dt>Убийств с пистолета</dt><dd>${fmt(s.pistol_kills, 0)}</dd>
            <dt>Убийств ножом</dt><dd>${fmt(s.knife_kills, 0)}</dd>
            <dt>Убийств Zeus</dt><dd>${fmt(s.zeus_kills, 0)}</dd>
            <dt>Ассистов за раунд</dt><dd>${fmt(s.assists_per_round)}</dd>
          </dl>
        </div>
      </div>

      <div class="section" style="display:flex;gap:10px;flex-wrap:wrap">
        <a class="btn" href="/player/${encodeURIComponent(nick)}/matches${App.filterQuery(filters)}">${I.list} Все матчи</a>
        <a class="btn" href="/player/${encodeURIComponent(nick)}/insights${App.filterQuery(filters)}">${I.target} Сильные и слабые стороны</a>
        <button class="btn btn-primary" data-ai>${I.spark} Разбор от ИИ</button>
      </div>
    `;

    host.querySelector("[data-ai]").addEventListener("click", () => App.openAssistant(""));

    const labels = chrono.map((m) => fmtDate(m.finished_at));
    const tip = (i) => {
      const m = chrono[i];
      return `${esc(fmtDate(m.finished_at, true))} · ${esc(mapName(m.map))} · <b style="color:${m.win ? "var(--good)" : "var(--bad)"}">${m.player_score}:${m.opponent_score}</b>`;
    };
    const kd = chrono.map((m) => m.kd);
    App.lineChart(document.getElementById("ch-kd"), {
      labels, tipTitle: tip, ref: 1, refLabel: "K/D = 1",
      series: [
        { name: "K/D", color: "#ff5500", values: kd, width: 1.5, opacity: 0.35, dots: true, dotColor: (i) => (chrono[i].win ? "#3ddc84" : "#ff4d5e") },
        { name: "Среднее за 5", color: "#ff5500", values: App.rolling(kd), width: 2.5 },
      ],
    });
    const adr = chrono.map((m) => m.adr);
    App.lineChart(document.getElementById("ch-adr"), {
      labels, tipTitle: tip, ref: bench && bench.metrics.adr ? bench.metrics.adr.avg : null, refLabel: "норма уровня",
      format: (v) => fmt(v, 1), height: 200,
      series: [
        { name: "ADR", color: "#ff5500", values: adr, width: 1.5, opacity: 0.35, dots: true },
        { name: "Среднее за 5", color: "#ff5500", values: App.rolling(adr), width: 2.5 },
      ],
    });
  }

  boot();
})();
