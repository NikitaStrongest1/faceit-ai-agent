(function () {
  const { esc, fmt, pct, fmtDate, mapName, api, isNum, icons: I } = App;
  const m = location.pathname.match(/^\/player\/([^/]+)\/match\/([^/]+)/);
  const nick = decodeURIComponent(m[1]);
  const matchId = decodeURIComponent(m[2]);
  App.renderHeader("matches");

  const root = document.getElementById("app");
  const ME = "#ff5500", TEAM = "#c2551f", ENEMY = "#4fa8ff";

  const AXES = [
    { key: "kd", label: "K/D", min: 0.3, max: 2, digits: 2 },
    { key: "adr", label: "ADR", min: 40, max: 130, digits: 1 },
    { key: "hs_percent", label: "HS%", min: 15, max: 85, digits: 0, suffix: "%" },
    { key: "kr", label: "K/R", min: 0.4, max: 1.2, digits: 2 },
    { key: "entry_win_rate", label: "Entry", min: 0, max: 100, digits: 0, suffix: "%" },
  ];

  let profile, data, mainPlayer = null, selected = null;
  const everyoneById = new Map();
  const avgCache = new Map();   // ник -> {status, stats, error}

  // ИИ-ассистент разбирает того, кто выбран сейчас
  App.initAssistant(() => ({ nickname: selected ? selected.nickname : nick, filter: {} }));

  async function boot() {
    root.innerHTML = App.loading("Загружаем матч…");
    try {
      [profile, data] = await Promise.all([
        api(`/api/players/${encodeURIComponent(nick)}`),
        api(`/api/matches/${encodeURIComponent(matchId)}?nickname=${encodeURIComponent(nick)}`),
      ]);
    } catch (e) {
      root.innerHTML = App.errorState(e, boot);
      return;
    }
    data.teams.forEach((t, ti) => t.players.forEach((p) => everyoneById.set(p.player_id, { ...p, team: ti })));
    mainPlayer = [...everyoneById.values()].find((p) =>
      p.player_id === profile.faceit_player_id ||
      String(p.nickname).toLowerCase() === String(profile.nickname).toLowerCase()) || null;

    const want = new URLSearchParams(location.search).get("p");
    selected = (want && everyoneById.get(want)) || mainPlayer || [...everyoneById.values()][0];
    renderPage();
  }

  // ---------- страница ----------

  function myTeamIndex() {
    return mainPlayer ? mainPlayer.team : 0;
  }

  function renderPage() {
    const my = data.teams[myTeamIndex()];
    const enemy = data.teams[1 - myTeamIndex()] || data.teams[1];
    const win = my && my.win;
    const when = data.finished_at || (data.player && data.player.finished_at);
    document.title = `${mapName(data.map)} ${my?.score}:${enemy?.score} · ${profile.nickname} · FaceitStats`;
    const P = `/player/${encodeURIComponent(nick)}`;

    root.innerHTML = `
      <div style="margin-bottom:14px"><a class="btn btn-sm btn-ghost" href="${P}/matches">← К матчам ${esc(profile.nickname)}</a></div>
      <section class="match-hero">
        <div class="team">${esc(my?.name || "Команда игрока")}<small>команда ${esc(profile.nickname)}</small></div>
        <div class="sc">
          <div class="n"><span class="${win ? "w" : "l"}">${my?.score ?? "—"}</span> : <span class="${win ? "l" : "w"}">${enemy?.score ?? "—"}</span></div>
          <div class="m">${esc(mapName(data.map))} · ${fmt(data.rounds, 0)} раундов · ${esc(fmtDate(when, true))}</div>
          <div style="margin-top:10px;display:flex;gap:6px;justify-content:center;flex-wrap:wrap">
            ${App.pill(win ? "Победа" : "Поражение", win ? "good" : "bad")}
            <span class="pill norm">1-я половина ${my?.first_half ?? "—"}:${enemy?.first_half ?? "—"}</span>
            <span class="pill norm">2-я половина ${my?.second_half ?? "—"}:${enemy?.second_half ?? "—"}</span>
            ${(my?.overtime || enemy?.overtime) ? `<span class="pill orange">OT ${my.overtime}:${enemy.overtime}</span>` : ""}
          </div>
        </div>
        <div class="team r">${esc(enemy?.name || "Соперники")}<small>соперники</small></div>
      </section>

      <section class="card picker">
        <div class="card-head"><h2>Выберите игрока для анализа</h2><span class="hint">все 10 участников матча</span></div>
        <div class="picker-teams">
          ${[my, enemy].filter(Boolean).map((t, i) => `
            <div class="picker-team">
              <div class="picker-label">${i === 0 ? "Команда игрока" : "Соперники"} ${App.pill(t.score ?? "—", t.win ? "good" : "bad")}</div>
              <div class="picker-chips">
                ${t.players.map((p) => `
                  <button class="pchip ${i === 0 ? "a" : "b"}" data-pid="${esc(p.player_id)}">
                    ${mainPlayer && p.player_id === mainPlayer.player_id ? '<span class="star" title="Игрок, чей это матч">★</span>' : ""}
                    <span class="pn">${esc(p.nickname)}</span>
                    <span class="pk">${p.kills}/${p.deaths}/${p.assists}</span>
                  </button>`).join("")}
              </div>
            </div>`).join("")}
        </div>
      </section>

      <div id="focus" class="section"></div>

      <div class="grid grid-2 section">
        <div class="card">
          <div class="card-head"><h2>ADR игроков</h2>${App.legend([[ME, "Выбранный игрок"], [TEAM, "Команда игрока"], [ENEMY, "Соперники"]])}</div>
          <div id="ch-adr"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Убийства и смерти</h2>${App.legend([["#ff5500", "Убийства: команда игрока"], [ENEMY, "Убийства: соперники"], ["#5a5a64", "Смерти"]])}</div>
          <div id="ch-kills"></div>
        </div>
      </div>

      <section class="section stack" style="gap:14px">
        <div class="card-head" style="margin:0"><h2>Составы</h2><span class="hint muted">нажмите на строку, чтобы выбрать игрока</span></div>
        <div id="tables"></div>
      </section>

      <div class="section" style="display:flex;gap:10px;flex-wrap:wrap">
        <a class="btn" target="_blank" rel="noopener" href="https://www.faceit.com/ru/cs2/room/${encodeURIComponent(matchId)}">${I.open} Комната матча на FACEIT</a>
      </div>`;

    root.querySelectorAll(".pchip").forEach((b) => b.addEventListener("click", () => select(b.dataset.pid, true)));
    select(selected.player_id, false);
  }

  function table(team, teamIndex) {
    return `<div class="table-wrap"><table class="data">
      <thead><tr>
        <th>${esc(team.name || "Команда")} ${App.pill(team.score ?? "—", team.win ? "good" : "bad")}</th>
        <th class="num">K</th><th class="num">D</th><th class="num">A</th><th class="num">K/D</th>
        <th class="num">ADR</th><th class="num">HS%</th><th class="num">MVP</th><th class="num">Entry</th>
        <th class="num">Мультикиллы</th><th class="num">Клатчи</th><th class="num">Урон гранат</th>
      </tr></thead>
      <tbody>${team.players.map((p) => `
        <tr class="click ${selected && p.player_id === selected.player_id ? "me" : ""}" data-pid="${esc(p.player_id)}" title="Выбрать ${esc(p.nickname)}">
          <td><b>${mainPlayer && p.player_id === mainPlayer.player_id ? '<span style="color:var(--orange)">★</span> ' : ""}${esc(p.nickname)}</b></td>
          <td class="num">${fmt(p.kills, 0)}</td><td class="num">${fmt(p.deaths, 0)}</td><td class="num">${fmt(p.assists, 0)}</td>
          <td class="num">${App.pillBy(fmt(p.kd), p.kd, 1)}</td>
          <td class="num">${App.pillBy(fmt(p.adr, 1), p.adr, 80)}</td>
          <td class="num">${pct(p.hs_percent, 0)}</td>
          <td class="num">${fmt(p.mvps, 0)}</td>
          <td class="num">${fmt(p.entry_wins, 0)}/${fmt(p.entry_count, 0)}</td>
          <td class="num">${p.multikills || "—"}</td>
          <td class="num">${(p.one_v_one_wins || 0) + (p.one_v_two_wins || 0) || "—"}</td>
          <td class="num">${fmt(p.utility_damage, 0)}</td>
        </tr>`).join("")}</tbody></table></div>`;
  }

  // ---------- выбор игрока ----------

  function select(pid, userAction) {
    const p = everyoneById.get(pid);
    if (!p) return;
    selected = p;

    const sp = new URLSearchParams(location.search);
    if (mainPlayer && pid === mainPlayer.player_id) sp.delete("p"); else sp.set("p", pid);
    history.replaceState(null, "", location.pathname + (sp.toString() ? "?" + sp : ""));

    root.querySelectorAll(".pchip").forEach((b) => b.classList.toggle("on", b.dataset.pid === pid));
    const my = data.teams[myTeamIndex()];
    const enemy = data.teams[1 - myTeamIndex()];
    document.getElementById("tables").innerHTML = table(my, 0) + (enemy ? table(enemy, 1) : "");
    root.querySelectorAll("#tables tr.click").forEach((tr) => tr.addEventListener("click", () => select(tr.dataset.pid, true)));

    renderFocus();
    drawCharts();
    if (userAction) document.getElementById("focus").scrollIntoView({ behavior: "smooth", block: "start" });
    loadAverage(p);
  }

  /** Обычная игра выбранного игрока: последние 50 матчей. Новый игрок импортируется с FACEIT. */
  async function loadAverage(p) {
    const key = p.nickname.toLowerCase();
    if (avgCache.has(key)) return;
    avgCache.set(key, { status: "loading" });
    try {
      const prof = await api(`/api/players/${encodeURIComponent(p.nickname)}`);
      const stats = await api(`/api/players/${encodeURIComponent(p.nickname)}/stats?last_n=50`);
      avgCache.set(key, { status: "ok", stats, profile: prof });
    } catch (e) {
      avgCache.set(key, { status: "error", error: App.friendlyError(e) });
    }
    if (selected && selected.nickname.toLowerCase() === key) renderFocus();
  }

  function renderFocus() {
    const p = selected;
    const host = document.getElementById("focus");
    const st = avgCache.get(p.nickname.toLowerCase()) || { status: "loading" };
    const avg = st.status === "ok" ? st.stats : null;
    const prof = st.status === "ok" ? st.profile : null;
    const isMain = mainPlayer && p.player_id === mainPlayer.player_id;
    const teamWin = data.teams[p.team] && data.teams[p.team].win;
    const enc = encodeURIComponent(p.nickname);

    const cmp = (k, digits = 1, suffix = "") => {
      const v = p[k];
      const a = avg && avg[k];
      return `${App.pillBy(fmt(v, digits) + suffix, v, a)}${isNum(a) ? `<div class="muted" style="font-size:11px;margin-top:4px">обычно ${fmt(a, digits)}${suffix}</div>` : ""}`;
    };

    let radarNote = "";
    if (st.status === "loading") {
      radarNote = `<div class="focus-loading"><div class="loader" style="width:26px;height:26px;margin:0"></div>
        <div>Загружаем историю ${esc(p.nickname)} с FACEIT, чтобы сравнить с обычной игрой. ${App.since()}</div></div>`;
    } else if (st.status === "error") {
      radarNote = `<div class="notice err" style="margin-bottom:10px">${I.warn}<div>Историю загрузить не удалось: ${esc(st.error)}</div></div>`;
    }

    host.innerHTML = `
      <div class="focus-head">
        <div class="avatar" style="width:52px;height:52px;font-size:18px">${App.initials(p.nickname)}</div>
        <div style="min-width:0;flex:1">
          <div class="eyebrow" style="margin:0">${isMain ? "Игрок, чей это матч" : (p.team === myTeamIndex() ? "Тиммейт" : "Соперник")}</div>
          <h2 style="font-size:22px;letter-spacing:0;text-transform:none;color:var(--text)">${esc(p.nickname)}
            ${prof ? App.levelBadge(prof.skill_level) : ""} ${prof && prof.current_elo ? `<span style="color:var(--orange);font-size:16px">${fmt(prof.current_elo, 0)} ELO</span>` : ""}</h2>
        </div>
        ${App.pill(teamWin ? "Победа" : "Поражение", teamWin ? "good" : "bad")}
      </div>

      <div class="grid grid-3">
        <div class="card">
          <div class="card-head"><h2>Матч против обычной игры</h2></div>
          ${radarNote}
          <div id="ch-radar"></div>
        </div>
        <div class="card span-2">
          <div class="card-head"><h2>${esc(p.nickname)} в этом матче</h2><span class="hint">«обычно» — среднее за последние 50 матчей</span></div>
          <div class="mini-stats">
            <div><div class="l">K / D / A</div><div class="v">${p.kills} / ${p.deaths} / ${p.assists}</div></div>
            <div><div class="l">K/D</div><div class="v">${cmp("kd", 2)}</div></div>
            <div><div class="l">ADR</div><div class="v">${cmp("adr", 1)}</div></div>
            <div><div class="l">HS%</div><div class="v">${cmp("hs_percent", 0, "%")}</div></div>
            <div><div class="l">K/R</div><div class="v">${cmp("kr", 2)}</div></div>
            <div><div class="l">MVP</div><div class="v">${fmt(p.mvps, 0)}</div></div>
            <div><div class="l">Entry</div><div class="v">${fmt(p.entry_wins, 0)} из ${fmt(p.entry_count, 0)}</div></div>
            <div><div class="l">Первые убийства</div><div class="v">${fmt(p.first_kills, 0)}</div></div>
            <div><div class="l">Клатчи 1v1 / 1v2</div><div class="v">${fmt(p.one_v_one_wins, 0)}/${fmt(p.one_v_one_count, 0)} · ${fmt(p.one_v_two_wins, 0)}/${fmt(p.one_v_two_count, 0)}</div></div>
            <div><div class="l">Мультикиллы</div><div class="v">${p.double_kills || 0}×2K ${p.triple_kills || 0}×3K ${p.quadro_kills || 0}×4K</div></div>
            <div><div class="l">Урон гранатами</div><div class="v">${fmt(p.utility_damage, 0)}</div></div>
            <div><div class="l">Флешки / ослеплено</div><div class="v">${fmt(p.flash_count, 0)} / ${fmt(p.enemies_flashed, 0)}</div></div>
          </div>
          <div class="focus-actions">
            <a class="btn btn-sm" href="/player/${enc}">${I.chart} Дашборд</a>
            <a class="btn btn-sm" href="/player/${enc}/maps">Карты</a>
            <a class="btn btn-sm" href="/player/${enc}/matches">${I.list} Матчи</a>
            <a class="btn btn-sm" href="/player/${enc}/insights">${I.target} Сильные стороны</a>
            ${isMain ? "" : `<a class="btn btn-sm" href="/compare?a=${encodeURIComponent(profile.nickname)}&b=${enc}">${I.vs} Сравнить с ${esc(profile.nickname)}</a>`}
            <button class="btn btn-sm btn-primary" data-ai>${I.spark} Разбор ИИ</button>
          </div>
        </div>
      </div>`;

    host.querySelector("[data-ai]").addEventListener("click", () => App.openAssistant(""));

    App.radar(document.getElementById("ch-radar"), {
      axes: AXES,
      series: [
        { name: "Этот матч", color: "#ff5500", values: p },
        ...(avg ? [{ name: "Обычно (50 матчей)", color: "#a8a8b3", values: avg, dashed: true }] : []),
      ],
      showValues: true,
      legend: true,
    });
  }

  function drawCharts() {
    const mi = myTeamIndex();
    const everyone = [...everyoneById.values()].sort((a, b) => (a.team === mi ? 0 : 1) - (b.team === mi ? 0 : 1));
    const byAdr = everyone.slice().sort((a, b) => (b.adr || 0) - (a.adr || 0));
    const color = (p) => (p.player_id === selected.player_id ? ME : p.team === mi ? TEAM : ENEMY);
    App.barChart(document.getElementById("ch-adr"), {
      categories: byAdr.map((p) => p.nickname.slice(0, 7)), height: 230,
      series: [{ name: "ADR", color: ME, values: byAdr.map((p) => p.adr) }],
      colorFor: (si, i) => color(byAdr[i]),
      tipTitle: (i) => esc(byAdr[i].nickname),
    });
    App.barChart(document.getElementById("ch-kills"), {
      categories: everyone.map((p) => p.nickname.slice(0, 7)), height: 230,
      series: [
        { name: "Убийства", color: "#ff5500", values: everyone.map((p) => p.kills) },
        { name: "Смерти", color: "#5a5a64", values: everyone.map((p) => p.deaths) },
      ],
      format: (v) => fmt(v, 0),
      colorFor: (si, i) => (si === 1 ? "#5a5a64" : everyone[i].team === mi ? "#ff5500" : ENEMY),
      tipTitle: (i) => esc(everyone[i].nickname),
    });
  }

  boot();
})();
