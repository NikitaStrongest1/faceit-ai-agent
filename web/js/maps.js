(function () {
  const { esc, fmt, pct, mapName, api, isNum } = App;
  const nick = App.nickFromPath();
  App.renderHeader("maps");
  App.initAssistant();

  const root = document.getElementById("app");
  let filters = App.readFilters();
  filters.map = "";

  async function boot() {
    root.innerHTML = App.loading("Считаем статистику по картам…");
    let profile;
    try {
      profile = await api(`/api/players/${encodeURIComponent(nick)}`);
    } catch (e) {
      root.innerHTML = App.errorState(e, boot);
      return;
    }
    document.title = `${profile.nickname} · Карты · FaceitStats`;
    App.setLastNick(profile.nickname);
    root.innerHTML = `
      ${App.playerHero(profile, "Статистика по картам")}
      <div id="filters"></div>
      <div id="content"></div>`;
    App.bindSync(root, nick, boot);
    App.filterBar(document.getElementById("filters"), filters, {
      showMap: false,
      onChange: (f) => { filters = f; App.writeFilters(f); load(profile); },
    });
    load(profile);
  }

  let seq = 0;
  async function load(profile) {
    const my = ++seq;
    const c = document.getElementById("content");
    c.style.opacity = ".5";
    const q = App.filterQuery(filters);
    const base = `/api/players/${encodeURIComponent(nick)}`;
    try {
      const [maps, overall] = await Promise.all([api(`${base}/maps${q}`), api(`${base}/stats${q}`)]);
      if (my !== seq) return;
      render(c, maps, overall);
    } catch (e) {
      if (my === seq) c.innerHTML = App.errorState(e, () => load(profile));
    }
    c.style.opacity = "";
  }

  function render(c, maps, overall) {
    if (!maps.length) {
      c.innerHTML = `<div class="state"><h3>Нет матчей по этому фильтру</h3><p>Выберите другой период.</p></div>`;
      return;
    }
    const sorted = maps.slice().sort((a, b) => b.matches - a.matches);
    const enough = sorted.filter((m) => m.matches >= 3);
    const best = enough.length > 1 ? enough.reduce((a, m) => (m.win_rate > a.win_rate ? m : a)) : null;
    const worst = enough.length > 1 ? enough.reduce((a, m) => (m.win_rate < a.win_rate ? m : a)) : null;
    const q = App.filterQuery(filters);

    c.innerHTML = `
      <div class="grid grid-2">
        <div class="card">
          <div class="card-head"><h2>Win rate по картам</h2><span class="hint">зелёный — 50% и выше</span></div>
          <div id="ch-wr"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Сколько сыграно</h2>${App.legend([["#3ddc84", "Победы"], ["#ff4d5e", "Поражения"]])}</div>
          <div id="ch-count"></div>
        </div>
      </div>

      <div class="card-head section"><h2>Каждая карта</h2>
        ${App.legend([["#ff5500", "Карта"], ["#a8a8b3", "Среднее по всем картам", true]])}</div>
      <div class="map-grid" style="grid-template-columns:repeat(auto-fill,minmax(300px,1fr))">
        ${sorted.map((m, i) => `
          <div class="card map-radar-card">
            <div class="head">
              <div><div class="mn">${esc(mapName(m.map))}</div>
                <div class="muted" style="font-size:12px">${m.matches} матчей · ${fmt(m.rounds, 0)} раундов</div></div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">
                ${m === best ? App.pill("лучшая", "good") : ""}${m === worst ? App.pill("худшая", "bad") : ""}
                ${App.pillBy(pct(m.win_rate, 0), m.win_rate, 50)}
              </div>
            </div>
            <div id="radar-${i}"></div>
            <div class="mini-stats" style="margin-top:8px">
              <div><div class="l">Счёт</div><div class="v">${App.pill(m.wins + "W", "good")} ${App.pill(m.losses + "L", "bad")}</div></div>
              <div><div class="l">K/R</div><div class="v">${App.pillBy(fmt(m.kr), m.kr, overall.kr)}</div></div>
              <div><div class="l">Урон гранат / раунд</div><div class="v">${fmt(m.utility_damage_per_round, 1)}</div></div>
            </div>
            <div style="margin-top:12px">
              <a class="btn btn-sm" href="/player/${encodeURIComponent(nick)}/matches${App.filterQuery({ ...filters, map: m.map })}">Матчи на карте →</a>
              <a class="btn btn-sm btn-ghost" href="/player/${encodeURIComponent(nick)}${App.filterQuery({ ...filters, map: m.map })}">Дашборд</a>
            </div>
          </div>`).join("")}
      </div>
      ${enough.length < sorted.length ? `<p class="muted" style="font-size:12px;margin-top:12px">Карты, где меньше 3 матчей, не участвуют в выборе лучшей и худшей.</p>` : ""}
    `;

    App.barChart(document.getElementById("ch-wr"), {
      categories: sorted.map((m) => mapName(m.map)), height: 220, min: 0, max: 100,
      series: [{ name: "Win rate", color: "#ff5500", values: sorted.map((m) => m.win_rate) }],
      format: (v) => fmt(v, 0) + "%",
      colorFor: (si, i, v) => (v >= 50 ? "#3ddc84" : "#ff4d5e"),
      tipTitle: (i) => `${esc(mapName(sorted[i].map))} · ${sorted[i].matches} матчей`,
    });
    App.barChart(document.getElementById("ch-count"), {
      categories: sorted.map((m) => mapName(m.map)), height: 220,
      series: [
        { name: "Победы", color: "#3ddc84", values: sorted.map((m) => m.wins) },
        { name: "Поражения", color: "#ff4d5e", values: sorted.map((m) => m.losses) },
      ],
      format: (v) => fmt(v, 0),
    });
    sorted.forEach((m, i) => {
      App.radar(document.getElementById(`radar-${i}`), {
        size: 280, noLegend: true,
        series: [
          { name: mapName(m.map), color: "#ff5500", values: m },
          { name: "Все карты", color: "#a8a8b3", values: overall, dashed: true },
        ],
        showValues: true,
      });
    });
  }

  boot();
})();
