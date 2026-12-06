(function () {
  const { esc, fmt, pct, mapName, api, isNum, icons: I } = App;
  const nick = App.nickFromPath();
  App.renderHeader("insights");
  App.initAssistant();

  const root = document.getElementById("app");
  let filters = App.readFilters();

  async function boot() {
    root.innerHTML = App.loading("Ищем сильные и слабые стороны…");
    let profile, maps;
    try {
      [profile, maps] = await Promise.all([
        api(`/api/players/${encodeURIComponent(nick)}`),
        api(`/api/players/${encodeURIComponent(nick)}/maps`).catch(() => []),
      ]);
    } catch (e) {
      root.innerHTML = App.errorState(e, boot);
      return;
    }
    document.title = `${profile.nickname} · Сильные стороны · FaceitStats`;
    App.setLastNick(profile.nickname);
    root.innerHTML = `
      ${App.playerHero(profile, "Сильные и слабые стороны")}
      <div id="filters"></div>
      <div id="content"></div>`;
    App.bindSync(root, nick, boot);
    App.filterBar(document.getElementById("filters"), filters, {
      maps: maps.map((m) => m.map),
      onChange: (f) => { filters = f; App.writeFilters(f); load(); },
    });
    load();
  }

  async function load() {
    const c = document.getElementById("content");
    c.style.opacity = ".5";
    try {
      const [data, catalog] = await Promise.all([
        api(`/api/players/${encodeURIComponent(nick)}/insights${App.filterQuery(filters)}`),
        App.trainingCatalog ? Promise.resolve(App.trainingCatalog) : api("/api/training/catalog").catch(() => null),
      ]);
      App.trainingCatalog = catalog;
      render(c, data);
    } catch (e) {
      c.innerHTML = App.errorState(e, load);
    }
    c.style.opacity = "";
  }

  // Разминка в DM: основа тренировки при любых слабых местах
  const WARMUP = { minutes: 15, focus: "Стрельба с места, прицел на уровне головы, короткие очереди." };

  function metricTags(metrics) {
    return Object.entries(metrics || {}).map(([k, v]) =>
      `<span class="tag norm">${esc(App.metricLabel(k))}: ${esc(App.metricValue(k, v))}</span>`).join("");
  }

  function card(item, kind) {
    return `<div class="insight ${kind}">
      <h3>${esc(item.label)}${item.relative ? ' <span class="tag norm">относительно</span>' : ""}</h3>
      <p>${esc(item.advice)}</p>
      <div class="metrics">${metricTags(item.metrics)}</div>
    </div>`;
  }

  function benchRow(key, r) {
    const b = r.benchmark;
    const lo = Math.min(b.p25, r.value), hi = Math.max(b.p75, r.value);
    const pad = (hi - lo) * 0.25 || 1;
    const x0 = lo - pad, x1 = hi + pad;
    const pos = (v) => ((v - x0) / (x1 - x0)) * 100;
    const tag = r.level === "above" ? '<span class="tag good">выше нормы</span>'
      : r.level === "below" ? '<span class="tag bad">ниже нормы</span>' : '<span class="tag norm">в норме</span>';
    const tip = `Норма уровня: ${App.metricValue(key, b.p25)} – ${App.metricValue(key, b.p75)}, среднее ${App.metricValue(key, b.avg)}`;
    return `<div class="bench" title="${esc(tip)}">
      <span class="name">${esc(App.metricLabel(key))}</span>
      <div class="bench-track">
        <div class="rail"></div>
        <div class="norm-zone" style="left:${pos(b.p25)}%;width:${pos(b.p75) - pos(b.p25)}%"></div>
        <div class="avg" style="left:${pos(b.avg)}%"></div>
        <div class="me ${r.level}" style="left:${pos(r.value)}%"></div>
      </div>
      <span class="val">${esc(App.metricValue(key, r.value))}</span>
      <span class="tagc">${tag}</span>
    </div>`;
  }

  function mapList(items, kind) {
    return items.map((m) => `
      <div class="bar-row" style="grid-template-columns:90px 1fr 120px">
        <span class="name">${esc(mapName(m.map))}</span>
        <div class="bar"><i style="width:${m.win_rate || 0}%;${kind === "ban" ? "background:var(--bad)" : "background:var(--good)"}"></i></div>
        <span class="val">${pct(m.win_rate, 0)} · K/D ${fmt(m.kd)}</span>
      </div>`).join("");
  }

  function render(c, d) {
    if (!d.enough_data) {
      c.innerHTML = `<div class="state"><h3>Мало данных</h3><p>${esc(d.note || "Нужно больше матчей по выбранному фильтру.")}</p></div>`;
      return;
    }
    const ratings = Object.entries(d.ratings || {}).sort((a, b) => b[1].score - a[1].score);
    const m = d.maps || {};

    c.innerHTML = `
      <div class="grid grid-3">
        <div>
          <h2 style="margin-bottom:12px;color:var(--good)">▲ Сильные стороны</h2>
          <div class="stack">${d.strengths.length ? d.strengths.map((s) => card(s, "strength")).join("")
            : '<div class="insight"><p>Явно сильных сторон выше нормы уровня не нашлось. Смотрите показатели ниже.</p></div>'}</div>
        </div>
        <div>
          <h2 style="margin-bottom:12px;color:var(--bad)">▼ Зоны роста</h2>
          <div class="stack">${d.weaknesses.map((s) => card(s, "weakness")).join("")}</div>
        </div>
        <div>
          <h2 style="margin-bottom:12px;color:var(--orange)">● Роль и карты</h2>
          <div class="stack">
            ${(d.roles || []).map((s) => card(s, "role")).join("") ||
              '<div class="insight role"><h3>Универсальный игрок</h3><p>Явной роли по статистике не видно: доля AWP-убийств и entry в пределах нормы.</p></div>'}
            <div class="card">
              <div class="card-head"><h2>Карты</h2>${m.big_gap ? '<span class="tag orange">большой разрыв</span>' : ""}</div>
              ${m.enough_data ? `
                <div class="muted" style="font-size:12px;margin-bottom:4px">Брать</div>${mapList(m.pick || [], "pick")}
                <div class="muted" style="font-size:12px;margin:10px 0 4px">Банить</div>${mapList(m.ban || [], "ban")}
                <p class="sub" style="font-size:13px;margin:12px 0 0">${esc(App.prettyMaps(m.note))}</p>`
              : `<p class="sub" style="margin:0">${esc(App.prettyMaps(m.note || "Мало данных по картам."))}</p>`}
            </div>
          </div>
        </div>
      </div>

      ${d.training && d.training.focuses && d.training.focuses.length ? `<div class="section">${App.trainingBlock(d.training, null, { warmup: WARMUP })}</div>` : ""}

      <div class="card section">
        <div class="card-head">
          <h2>Показатели против нормы уровня</h2>
          <div class="legend">
            <span><i style="background:#3a3a44"></i>норма (25–75%)</span>
            <span><i style="background:#55555f;width:2px"></i>среднее</span>
            <span><i style="background:var(--good);border-radius:50%"></i>выше</span>
            <span><i style="background:var(--orange);border-radius:50%"></i>в норме</span>
            <span><i style="background:var(--bad);border-radius:50%"></i>ниже</span>
          </div>
        </div>
        ${ratings.map(([k, r]) => benchRow(k, r)).join("")}
        <p class="muted" style="font-size:12px;margin:12px 0 0">
          Источник нормы: ${d.benchmark_source === "database" ? "игроки того же уровня в базе" : "фиксированные пороги для уровней 8–10"}.
        </p>
      </div>

      <div class="section" style="display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn btn-primary" data-ai>${I.spark} Получить план от ИИ</button>
        <a class="btn" href="/compare?a=${encodeURIComponent(nick)}">${I.vs} Сравнить с другим игроком</a>
      </div>`;
    c.querySelector("[data-ai]").addEventListener("click", () => App.openAssistant(""));
  }

  boot();
})();
