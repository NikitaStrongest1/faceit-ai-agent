(function () {
  const { esc, fmt, fmtDate, mapName, api, isNum, levelBadge, initials, icons: I } = App;
  App.renderHeader("compare");
  App.initAssistant();

  const root = document.getElementById("app");
  const sp = new URLSearchParams(location.search);
  let mode = sp.get("mode") === "periods" ? "periods" : "players";
  let filters = App.readFilters();

  const A = "#ff5500", B = "#4fa8ff";
  const DUEL = ["win_rate", "kd", "adr", "hs_percent", "kr", "entry_win_rate", "first_kills_per_round",
    "clutch_1v1_win_rate", "utility_damage_per_match", "flash_success_rate", "multikills_per_round"];

  const iso = (d) => d.toISOString().slice(0, 10);
  const daysAgo = (n) => iso(new Date(Date.now() - n * 86400000));

  function shell() {
    root.innerHTML = `
      <div class="page-title">
        <div><div class="eyebrow">Сравнение</div><h1>${mode === "players" ? "Игрок против игрока" : "Игрок в двух периодах"}</h1></div>
        <div class="tabs" style="margin:0">
          <button data-mode="players" class="${mode === "players" ? "on" : ""}">Два игрока</button>
          <button data-mode="periods" class="${mode === "periods" ? "on" : ""}">Два периода</button>
        </div>
      </div>
      <form id="form" class="filters" autocomplete="off"></form>
      <div id="filters"></div>
      <div id="result"></div>`;
    root.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => {
      mode = b.dataset.mode;
      const p = new URLSearchParams(location.search);
      if (mode === "periods") p.set("mode", "periods"); else p.delete("mode");
      history.replaceState(null, "", "/compare?" + p.toString());
      shell();
    }));
    if (mode === "players") playersForm(); else periodsForm();
  }

  // ---------- два игрока ----------

  function playersForm() {
    const form = document.getElementById("form");
    const a = sp.get("a") || App.lastNick();
    const b = sp.get("b") || "";
    form.innerHTML = `
      <div class="field" style="flex:1;min-width:180px"><label style="color:${A}">Игрок A</label>
        <input class="input" name="a" value="${esc(a)}" placeholder="Ник первого игрока" required></div>
      <button type="button" class="btn btn-ghost" data-swap title="Поменять местами" style="align-self:flex-end">⇄</button>
      <div class="field" style="flex:1;min-width:180px"><label style="color:${B}">Игрок B</label>
        <input class="input" name="b" value="${esc(b)}" placeholder="Ник второго игрока" required></div>
      <button class="btn btn-primary" style="align-self:flex-end">${I.vs} Сравнить</button>`;
    form.querySelector("[data-swap]").addEventListener("click", () => {
      const x = form.a.value; form.a.value = form.b.value; form.b.value = x;
    });
    form.addEventListener("submit", (e) => { e.preventDefault(); runPlayers(); });

    App.filterBar(document.getElementById("filters"), filters, {
      onChange: (f) => { filters = f; App.writeFilters(f); if (form.a.value && form.b.value) runPlayers(); },
    });
    if (a && b) runPlayers();
    else document.getElementById("result").innerHTML =
      `<div class="state"><h3>Введите два ника</h3><p>Оба игрока получат одинаковые фильтры: число матчей, период и карту.</p></div>`;
  }

  let seq = 0;
  async function runPlayers() {
    const form = document.getElementById("form");
    const a = form.a.value.trim(), b = form.b.value.trim();
    if (!a || !b) return;
    if (a.toLowerCase() === b.toLowerCase()) { App.toast("Выберите двух разных игроков", true); return; }
    const p = new URLSearchParams(location.search);
    p.set("a", a); p.set("b", b);
    history.replaceState(null, "", "/compare?" + p.toString());
    App.setLastNick(a);

    const my = ++seq;
    const res = document.getElementById("result");
    res.innerHTML = App.loading("Сравниваем игроков…");
    try {
      const [pa, pb] = await Promise.all([
        api(`/api/players/${encodeURIComponent(a)}`),
        api(`/api/players/${encodeURIComponent(b)}`),
      ]);
      const data = await api(`/api/compare${App.filterQuery(filters, { a, b })}`);
      if (my !== seq) return;
      renderPlayers(res, pa, pb, neutral(data));
    } catch (e) {
      if (my === seq) res.innerHTML = App.errorState(e, runPlayers);
    }
  }

  function side(cls, p, wins, total, extra) {
    return `<div class="vs-side ${cls}">
      <div class="avatar" style="width:56px;height:56px;font-size:20px">${initials(p.nickname)}</div>
      <div style="min-width:0">
        <div class="nick"><a href="/player/${encodeURIComponent(p.nickname)}">${esc(p.nickname)}</a></div>
        <div class="meta">${extra}</div>
      </div>
      <div class="score"><b>${wins}</b>из ${total} лучше</div>
    </div>`;
  }

  const KEY_NUMBERS = ["win_rate", "kd", "adr", "hs_percent", "kr", "kills_per_match"];
  const PERCENTS = [
    ["entry_win_rate", "Entry"], ["clutch_1v1_win_rate", "Клатчи 1v1"], ["clutch_1v2_win_rate", "Клатчи 1v2"],
    ["flash_success_rate", "Флешки"], ["utility_success_rate", "Гранаты"],
  ];
  const PER_ROUND = [
    ["first_kills_per_round", "Первые убийства"], ["multikills_per_round", "Мультикиллы"],
    ["flashes_per_match", "Флешки"], ["enemies_flashed_per_match", "Ослеплено"],
  ];

  /** Ключевые показатели цифрами: лучшее значение в зелёной плашке, худшее в красной. */
  function keyNumbers(cmp, la, lb) {
    const byKey = Object.fromEntries(cmp.map((r) => [r.metric, r]));
    const cell = (r, side) => {
      const v = App.metricValue(r.metric, r[side]);
      if (!r.better) return App.pill(v, "norm");
      return App.pill(v, r.better === side ? "good" : "bad");
    };
    return `<table class="data" style="background:transparent">
      <thead><tr><th>Показатель</th><th class="num cell-a">${esc(la)}</th><th class="num cell-b">${esc(lb)}</th></tr></thead>
      <tbody>${KEY_NUMBERS.filter((k) => byKey[k]).map((k) => `<tr>
        <td>${esc(App.metricLabel(k))}</td><td class="num">${cell(byKey[k], "a")}</td><td class="num">${cell(byKey[k], "b")}</td></tr>`).join("")}
      </tbody></table>`;
  }

  function compareTable(cmp, la, lb) {
    return `<details class="more"><summary>Все показатели в цифрах</summary>
      <div class="table-wrap"><table class="data">
      <thead><tr><th>Показатель</th><th class="num cell-a">${esc(la)}</th><th class="num cell-b">${esc(lb)}</th><th class="num">Разница</th></tr></thead>
      <tbody>${cmp.map((r) => {
        const m = App.METRICS[r.metric] || [0, 2];
        const diff = isNum(r.diff) ? (r.diff > 0 ? "+" : "") + fmt(r.diff, m[1]) + (m[2] === "%" ? " п.п." : "") : "—";
        return `<tr>
        <td>${esc(App.metricLabel(r.metric))}</td>
        <td class="num ${r.better === "a" ? "better" : r.better === "b" ? "worse" : ""}">${esc(App.metricValue(r.metric, r.a))}</td>
        <td class="num ${r.better === "b" ? "better" : r.better === "a" ? "worse" : ""}">${esc(App.metricValue(r.metric, r.b))}</td>
        <td class="num">${r.better ? App.pill(diff, r.better === "a" ? "good" : "bad") : `<span class="muted">${diff}</span>`}</td>
      </tr>`;
      }).join("")}</tbody></table></div></details>`;
  }

  // Количества (матчи, победы) зависят от объёма выборки, поэтому не участвуют в счёте «кто лучше».
  function neutral(d) {
    d.comparison.forEach((r) => { if (["matches", "rounds", "wins", "losses"].includes(r.metric)) r.better = null; });
    return d;
  }

  function score(cmp) {
    const a = cmp.filter((r) => r.better === "a").length;
    const b = cmp.filter((r) => r.better === "b").length;
    return { a, b, total: cmp.filter((r) => r.better).length };
  }

  /** Общие блоки для обоих режимов: радар, цифры, проценты, показатели за раунд. */
  function commonBlocks(la, lb) {
    return `
      <div class="grid grid-2">
        <div class="card">
          <div class="card-head"><h2>Основные показатели</h2></div>
          <div id="ch-radar"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>В цифрах</h2><span class="hint">зелёный — лучше</span></div>
          <div id="key-numbers"></div>
        </div>
      </div>
      <div class="grid grid-2 section">
        <div class="card">
          <div class="card-head"><h2>Успешность, %</h2>${App.legend([[A, la], [B, lb]])}</div>
          <div id="ch-pct"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>За раунд</h2>${App.legend([[A, la], [B, lb]])}</div>
          <div id="ch-round"></div>
        </div>
      </div>`;
  }

  function drawCommon(d, la, lb) {
    App.radar(document.getElementById("ch-radar"), {
      series: [
        { name: la, color: A, values: d.a },
        { name: lb, color: B, values: d.b },
      ],
    });
    document.getElementById("key-numbers").innerHTML = keyNumbers(d.comparison, la, lb);
    App.barChart(document.getElementById("ch-pct"), {
      categories: PERCENTS.map((p) => p[1]), height: 220, min: 0, max: 100,
      series: [
        { name: la, color: A, values: PERCENTS.map((p) => d.a[p[0]]) },
        { name: lb, color: B, values: PERCENTS.map((p) => d.b[p[0]]) },
      ],
      format: (v) => fmt(v, 0) + "%",
    });
    App.barChart(document.getElementById("ch-round"), {
      categories: PER_ROUND.map((p) => p[1]), height: 220,
      series: [
        { name: la, color: A, values: PER_ROUND.map((p) => d.a[p[0]]) },
        { name: lb, color: B, values: PER_ROUND.map((p) => d.b[p[0]]) },
      ],
      format: (v) => fmt(v, 2),
    });
  }

  function renderPlayers(res, pa, pb, d) {
    if (!d.a.matches || !d.b.matches) {
      res.innerHTML = `<div class="state"><h3>Не хватает матчей</h3><p>У ${esc(!d.a.matches ? pa.nickname : pb.nickname)} нет матчей по выбранным фильтрам.</p></div>`;
      return;
    }
    const sc = score(d.comparison);
    const meta = (p, s) => `${levelBadge(p.skill_level)} <b style="color:var(--text)">${fmt(p.current_elo, 0)}</b> ELO · ${s.matches} матчей`;
    const la = pa.nickname, lb = pb.nickname;
    res.innerHTML = `
      <div class="vs-head">
        ${side("a", pa, sc.a, sc.total, meta(pa, d.a))}
        <div class="vs-mid">VS</div>
        ${side("b", pb, sc.b, sc.total, meta(pb, d.b))}
      </div>
      ${commonBlocks(la, lb)}
      <div class="grid grid-2 section">
        <div class="card">
          <div class="card-head"><h2>Распределение K/D</h2><span class="hint">% матчей</span></div>
          <div id="ch-kd-hist"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Распределение ADR</h2><span class="hint">% матчей</span></div>
          <div id="ch-adr-hist"></div>
        </div>
      </div>
      <div class="grid grid-2 section">
        <div class="card">
          <div class="card-head"><h2>Форма: K/D, среднее за 5 матчей</h2>${App.legend([[A, la], [B, lb]])}</div>
          <div class="chart" id="ch-form"></div>
        </div>
        <div class="card">
          <div class="card-head"><h2>Win rate на общих картах</h2>${App.legend([[A, la], [B, lb]])}</div>
          <div id="ch-maps"></div>
        </div>
      </div>
      ${compareTable(d.comparison, la, lb)}`;

    drawCommon(d, la, lb);

    const fa = d.form.a.map((m) => m.kd), fb = d.form.b.map((m) => m.kd);
    App.histogram(document.getElementById("ch-kd-hist"), {
      name: "K/D", bin: 0.25, digits: 2, percent: true,
      series: [{ name: la, color: A, values: fa }, { name: lb, color: B, values: fb }],
    });
    App.histogram(document.getElementById("ch-adr-hist"), {
      name: "ADR", bin: 15, digits: 0, percent: true,
      series: [
        { name: la, color: A, values: d.form.a.map((m) => m.adr) },
        { name: lb, color: B, values: d.form.b.map((m) => m.adr) },
      ],
    });

    const n = Math.max(fa.length, fb.length);
    const pad = (arr) => Array(n - arr.length).fill(null).concat(App.rolling(arr));
    App.lineChart(document.getElementById("ch-form"), {
      labels: Array.from({ length: n }, (_, i) => (i === n - 1 ? "последний матч" : `−${n - 1 - i}`)),
      tipTitle: (i) => (i === n - 1 ? "Последний матч" : `${n - 1 - i} матчей назад`),
      ref: 1, height: 220,
      series: [
        { name: la, color: A, values: pad(fa), width: 2.5 },
        { name: lb, color: B, values: pad(fb), width: 2.5 },
      ],
    });

    const cm = d.common_maps;
    App.barChart(document.getElementById("ch-maps"), {
      categories: cm.map((m) => mapName(m.map)), height: 220, min: 0, max: 100,
      series: [
        { name: la, color: A, values: cm.map((m) => m.a.win_rate) },
        { name: lb, color: B, values: cm.map((m) => m.b.win_rate) },
      ],
      format: (v) => fmt(v, 0) + "%",
      tipTitle: (i) => `${esc(mapName(cm[i].map))} · матчей ${cm[i].a.matches} / ${cm[i].b.matches}`,
    });
  }

  // ---------- два периода ----------

  const PRESETS = [
    ["7 дней против прошлых 7", 7], ["30 дней против прошлых 30", 30],
    ["3 месяца против прошлых 3", 90], ["Полгода против прошлых полугода", 180],
  ];

  function periodsForm() {
    const form = document.getElementById("form");
    const nick = sp.get("nick") || sp.get("a") || App.lastNick();
    const v = (k, d) => sp.get(k) || d;
    form.innerHTML = `
      <div class="field" style="min-width:180px;flex:1"><label>Игрок</label>
        <input class="input" name="nick" value="${esc(nick)}" placeholder="Ник игрока" required></div>
      <div class="field"><label style="color:${A}">Период A (новый)</label>
        <div style="display:flex;gap:6px"><input type="date" class="input" name="a_from" value="${v("a_from", daysAgo(30))}"><input type="date" class="input" name="a_to" value="${v("a_to", daysAgo(0))}"></div></div>
      <div class="field"><label style="color:${B}">Период B (старый)</label>
        <div style="display:flex;gap:6px"><input type="date" class="input" name="b_from" value="${v("b_from", daysAgo(61))}"><input type="date" class="input" name="b_to" value="${v("b_to", daysAgo(31))}"></div></div>
      <div class="field"><label>Карта</label>
        <select class="select" name="map"><option value="">Все карты</option>
          ${["de_mirage", "de_inferno", "de_dust2", "de_nuke", "de_ancient", "de_anubis", "de_train", "de_overpass", "de_vertigo"]
            .map((m) => `<option value="${m}" ${sp.get("map") === m ? "selected" : ""}>${mapName(m)}</option>`).join("")}
        </select></div>
      <button class="btn btn-primary" style="align-self:flex-end">${I.vs} Сравнить</button>
      <div style="flex-basis:100%;display:flex;gap:6px;flex-wrap:wrap">
        ${PRESETS.map(([l, n]) => `<button type="button" class="btn btn-sm btn-ghost" data-preset="${n}">${l}</button>`).join("")}
      </div>`;
    document.getElementById("filters").innerHTML = "";
    document.getElementById("filters").className = "";
    form.querySelectorAll("[data-preset]").forEach((b) => b.addEventListener("click", () => {
      const n = Number(b.dataset.preset);
      form.a_from.value = daysAgo(n - 1); form.a_to.value = daysAgo(0);
      form.b_from.value = daysAgo(2 * n - 1); form.b_to.value = daysAgo(n);
      runPeriods();
    }));
    form.addEventListener("submit", (e) => { e.preventDefault(); runPeriods(); });
    if (nick) runPeriods();
    else document.getElementById("result").innerHTML =
      `<div class="state"><h3>Введите ник</h3><p>Сравним, как игрок играл в двух разных периодах.</p></div>`;
  }

  async function runPeriods() {
    const form = document.getElementById("form");
    const q = {
      nick: form.nick.value.trim(), a_from: form.a_from.value, a_to: form.a_to.value,
      b_from: form.b_from.value, b_to: form.b_to.value, map: form.map.value,
    };
    if (!q.nick) return;
    if ((q.a_from && q.a_to && q.a_from > q.a_to) || (q.b_from && q.b_to && q.b_from > q.b_to)) {
      App.toast("Начало периода позже конца", true);
      return;
    }
    const p = new URLSearchParams({ mode: "periods" });
    for (const [k, v] of Object.entries(q)) if (v) p.set(k, v);
    history.replaceState(null, "", "/compare?" + p.toString());
    App.setLastNick(q.nick);

    const my = ++seq;
    const res = document.getElementById("result");
    res.innerHTML = App.loading("Сравниваем периоды…");
    try {
      const prof = await api(`/api/players/${encodeURIComponent(q.nick)}`);
      const pq = new URLSearchParams();
      for (const k of ["a_from", "a_to", "b_from", "b_to", "map"]) if (q[k]) pq.set(k, q[k]);
      const d = await api(`/api/players/${encodeURIComponent(q.nick)}/compare-periods?${pq}`);
      if (my !== seq) return;
      renderPeriods(res, prof, neutral(d), q);
    } catch (e) {
      if (my === seq) res.innerHTML = App.errorState(e, runPeriods);
    }
  }

  function renderPeriods(res, prof, d, q) {
    const la = `${fmtDate(q.a_from)} — ${fmtDate(q.a_to)}`;
    const lb = `${fmtDate(q.b_from)} — ${fmtDate(q.b_to)}`;
    if (!d.a.matches || !d.b.matches) {
      res.innerHTML = `<div class="state"><h3>Нет матчей в одном из периодов</h3>
        <p>Период A: ${d.a.matches} матчей, период B: ${d.b.matches}. Выберите другие даты. Матчи в базе: с ${fmtDate(prof.first_match_at)} по ${fmtDate(prof.last_match_at)}.</p></div>`;
      return;
    }
    const sc = score(d.comparison);
    const box = (cls, title, s, wins) => `<div class="vs-side ${cls}">
      <div style="min-width:0"><div class="nick">${esc(title)}</div>
      <div class="meta">${s.matches} матчей · ${App.pill(s.wins + "W", "good")} ${App.pill(s.losses + "L", "bad")}</div></div>
      <div class="score"><b>${wins}</b>из ${sc.total} лучше</div></div>`;
    const verdict = sc.a > sc.b ? `${prof.nickname} прогрессирует: в новом периоде лучше по ${sc.a} показателям из ${sc.total}.`
      : sc.a < sc.b ? `В новом периоде результаты хуже: лучше только ${sc.a} показателей из ${sc.total}.` : "Игра на том же уровне.";
    res.innerHTML = `
      <div class="vs-head">${box("a", "A: " + la, d.a, sc.a)}<div class="vs-mid">VS</div>${box("b", "B: " + lb, d.b, sc.b)}</div>
      <div class="notice" style="margin-bottom:16px;background:var(--orange-soft);border-color:rgba(255,85,0,.35);color:var(--text)">${I.chart}<div>${esc(verdict)}</div></div>
      ${commonBlocks("Период A", "Период B")}
      ${compareTable(d.comparison, "Период A", "Период B")}`;
    drawCommon(d, "Период A", "Период B");
  }

  shell();
})();
