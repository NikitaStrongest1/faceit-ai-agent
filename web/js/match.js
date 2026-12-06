(function () {
  const { esc, fmt, pct, fmtDate, mapName, api, isNum, icons: I } = App;
  const m = location.pathname.match(/^\/player\/([^/]+)\/match\/([^/]+)/);
  const nick = decodeURIComponent(m[1]);
  const matchId = decodeURIComponent(m[2]);
  App.renderHeader("matches");
  App.initAssistant();

  const root = document.getElementById("app");
  const ME = "#ff5500", TEAM = "#c2551f", ENEMY = "#4fa8ff";

  const AXES = [
    { key: "kd", label: "K/D", min: 0.3, max: 2, digits: 2 },
    { key: "adr", label: "ADR", min: 40, max: 130, digits: 1 },
    { key: "hs_percent", label: "HS%", min: 15, max: 85, digits: 0, suffix: "%" },
    { key: "kr", label: "K/R", min: 0.4, max: 1.2, digits: 2 },
    { key: "entry_win_rate", label: "Entry", min: 0, max: 100, digits: 0, suffix: "%" },
  ];

  async function boot() {
    root.innerHTML = App.loading("Загружаем матч…");
    let profile, data, avg;
    try {
      [profile, data, avg] = await Promise.all([
        api(`/api/players/${encodeURIComponent(nick)}`),
        api(`/api/matches/${encodeURIComponent(matchId)}?nickname=${encodeURIComponent(nick)}`),
        api(`/api/players/${encodeURIComponent(nick)}/stats?last_n=50`).catch(() => null),
      ]);
    } catch (e) {
      root.innerHTML = App.errorState(e, boot);
      return;
    }
    render(profile, data, avg);
  }

  function findMe(data, profile) {
    for (const t of data.teams) {
      for (const p of t.players) {
        if (p.player_id === profile.faceit_player_id ||
            String(p.nickname).toLowerCase() === String(profile.nickname).toLowerCase()) return { team: t, me: p };
      }
    }
    return { team: data.teams[0], me: null };
  }

  function table(team, me, avgTeam) {
    return `<div class="table-wrap"><table class="data">
      <thead><tr>
        <th>${esc(team.name || "Команда")} ${App.pill(team.score ?? "—", team.win ? "good" : "bad")}</th>
        <th class="num">K</th><th class="num">D</th><th class="num">A</th><th class="num">K/D</th>
        <th class="num">ADR</th><th class="num">HS%</th><th class="num">MVP</th><th class="num">Entry</th>
        <th class="num">Мультикиллы</th><th class="num">Клатчи</th><th class="num">Урон гранат</th>
      </tr></thead>
      <tbody>${team.players.map((p) => `
        <tr class="${me && p.player_id === me.player_id ? "me" : ""}">
          <td><b>${esc(p.nickname)}</b></td>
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

  function render(profile, d, avg) {
    const { team: my, me } = findMe(d, profile);
    const enemy = d.teams.find((t) => t !== my) || d.teams[1];
    const win = my && my.win;
    const when = d.finished_at || (d.player && d.player.finished_at);
    document.title = `${mapName(d.map)} ${my?.score}:${enemy?.score} · ${profile.nickname} · FaceitStats`;
    const P = `/player/${encodeURIComponent(nick)}`;

    const cmp = (k, digits = 1, suffix = "", lower = false) => {
      const v = me && me[k];
      const a = avg && avg[k];
      return `${App.pillBy(fmt(v, digits) + suffix, v, a, lower)}${isNum(a) ? `<div class="muted" style="font-size:11px;margin-top:4px">обычно ${fmt(a, digits)}${suffix}</div>` : ""}`;
    };

    root.innerHTML = `
      <div style="margin-bottom:14px"><a class="btn btn-sm btn-ghost" href="${P}/matches">← К списку матчей</a></div>
      <section class="match-hero">
        <div class="team">${esc(my?.name || "Команда игрока")}<small>команда ${esc(profile.nickname)}</small></div>
        <div class="sc">
          <div class="n"><span class="${win ? "w" : "l"}">${my?.score ?? "—"}</span> : <span class="${win ? "l" : "w"}">${enemy?.score ?? "—"}</span></div>
          <div class="m">${esc(mapName(d.map))} · ${fmt(d.rounds, 0)} раундов · ${esc(fmtDate(when, true))}</div>
          <div style="margin-top:10px;display:flex;gap:6px;justify-content:center;flex-wrap:wrap">
            ${App.pill(win ? "Победа" : "Поражение", win ? "good" : "bad")}
            <span class="pill norm">1-я половина ${my?.first_half ?? "—"}:${enemy?.first_half ?? "—"}</span>
            <span class="pill norm">2-я половина ${my?.second_half ?? "—"}:${enemy?.second_half ?? "—"}</span>
            ${(my?.overtime || enemy?.overtime) ? `<span class="pill orange">OT ${my.overtime}:${enemy.overtime}</span>` : ""}
          </div>
        </div>
        <div class="team r">${esc(enemy?.name || "Соперники")}<small>соперники</small></div>
      </section>

      ${me ? `
      <div class="grid grid-3">
        <div class="card">
          <div class="card-head"><h2>Матч против своей нормы</h2></div>
          <div id="ch-radar"></div>
        </div>
        <div class="card span-2">
          <div class="card-head"><h2>${esc(me.nickname)} в этом матче</h2><span class="hint">«обычно» — среднее за последние 50 матчей</span></div>
          <div class="mini-stats">
            <div><div class="l">K / D / A</div><div class="v">${me.kills} / ${me.deaths} / ${me.assists}</div></div>
            <div><div class="l">K/D</div><div class="v">${cmp("kd", 2)}</div></div>
            <div><div class="l">ADR</div><div class="v">${cmp("adr", 1)}</div></div>
            <div><div class="l">HS%</div><div class="v">${cmp("hs_percent", 0, "%")}</div></div>
            <div><div class="l">K/R</div><div class="v">${cmp("kr", 2)}</div></div>
            <div><div class="l">MVP</div><div class="v">${fmt(me.mvps, 0)}</div></div>
            <div><div class="l">Entry</div><div class="v">${fmt(me.entry_wins, 0)} из ${fmt(me.entry_count, 0)}</div></div>
            <div><div class="l">Первые убийства</div><div class="v">${fmt(me.first_kills, 0)}</div></div>
            <div><div class="l">Клатчи 1v1 / 1v2</div><div class="v">${fmt(me.one_v_one_wins, 0)}/${fmt(me.one_v_one_count, 0)} · ${fmt(me.one_v_two_wins, 0)}/${fmt(me.one_v_two_count, 0)}</div></div>
            <div><div class="l">Мультикиллы</div><div class="v">${me.double_kills || 0}×2K ${me.triple_kills || 0}×3K ${me.quadro_kills || 0}×4K</div></div>
            <div><div class="l">Урон гранатами</div><div class="v">${fmt(me.utility_damage, 0)}</div></div>
            <div><div class="l">Флешки / ослеплено</div><div class="v">${fmt(me.flash_count, 0)} / ${fmt(me.enemies_flashed, 0)}</div></div>
          </div>
        </div>
      </div>` : `<div class="notice" style="margin-bottom:16px">${I.warn}<div>${esc(profile.nickname)} не найден в составах этого матча.</div></div>`}

      <div class="grid grid-2 section">
        <div class="card">
          <div class="card-head"><h2>ADR игроков</h2>${App.legend([[ME, profile.nickname], [TEAM, "Команда игрока"], [ENEMY, "Соперники"]])}</div>
          <div id="ch-adr"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Убийства и смерти</h2>${App.legend([["#ff5500", "Убийства: команда игрока"], [ENEMY, "Убийства: соперники"], ["#5a5a64", "Смерти"]])}</div>
          <div id="ch-kills"></div>
        </div>
      </div>

      <section class="section stack" style="gap:14px">
        <h2>Составы</h2>
        ${table(my, me)}
        ${enemy ? table(enemy, null) : ""}
      </section>

      <div class="section" style="display:flex;gap:10px;flex-wrap:wrap">
        <a class="btn" target="_blank" rel="noopener" href="https://www.faceit.com/ru/cs2/room/${encodeURIComponent(matchId)}">${I.open} Комната матча на FACEIT</a>
        <a class="btn" href="${P}">${I.chart} Дашборд игрока</a>
      </div>`;

    if (me) {
      App.radar(document.getElementById("ch-radar"), {
        axes: AXES,
        series: [
          { name: "Этот матч", color: "#ff5500", values: me },
          { name: "Обычно (50 матчей)", color: "#a8a8b3", values: avg || {}, dashed: true },
        ],
        showValues: true,
      });
    }

    const everyone = [...my.players.map((p) => ({ ...p, side: "my" })), ...(enemy ? enemy.players.map((p) => ({ ...p, side: "en" })) : [])];
    const byAdr = everyone.slice().sort((a, b) => (b.adr || 0) - (a.adr || 0));
    const color = (p) => (me && p.player_id === me.player_id ? ME : p.side === "my" ? TEAM : ENEMY);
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
      colorFor: (si, i) => (si === 1 ? "#5a5a64" : everyone[i].side === "my" ? "#ff5500" : ENEMY),
      tipTitle: (i) => esc(everyone[i].nickname),
    });
  }

  boot();
})();
