(function () {
  const { esc, fmt, pct, fmtDate, mapName, api, icons: I } = App;
  App.renderHeader("ai");
  App.initAssistant();

  const root = document.getElementById("app");
  const id = new URLSearchParams(location.search).get("id");

  function scoreRing(v) {
    const r = 52, c = 2 * Math.PI * r;
    const color = v >= 7 ? "var(--good)" : v >= 5 ? "var(--orange)" : "var(--bad)";
    return `<div class="score-ring" title="Общая оценка ИИ">
      <svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="${r}" fill="none" stroke="#24242a" stroke-width="10"/>
      <circle cx="60" cy="60" r="${r}" fill="none" stroke="${color}" stroke-width="10" stroke-linecap="round"
        stroke-dasharray="${(c * v) / 10} ${c}"/></svg>
      <div class="num"><div>${fmt(v, v % 1 ? 1 : 0)}<small>из 10</small></div></div></div>`;
  }

  function insightCard(item, kind) {
    const metrics = Object.entries(item.metrics || {}).map(([k, v]) =>
      `<span class="tag norm">${esc(App.metricLabel(k))}: ${esc(App.metricValue(k, v))}</span>`).join("");
    return `<div class="insight ${kind}"><h3>${esc(item.label)}</h3>
      ${kind !== "strength" ? `<p>${esc(item.advice)}</p>` : ""}
      ${metrics ? `<div class="metrics">${metrics}</div>` : ""}</div>`;
  }

  /** Рекомендации по правилам, когда ИИ недоступен. */
  function ruleBasedPlan(ins) {
    const w = ins.weaknesses || [];
    const m = ins.maps || {};
    let md = "### Над чем работать\n";
    w.forEach((x, i) => { md += `${i + 1}. **${x.label}.** ${x.advice}\n`; });
    if (m.enough_data) {
      md += "\n### Карты\n";
      md += `- Брать: ${(m.pick || []).map((p) => `${mapName(p.map)} (${pct(p.win_rate, 0)} побед)`).join(", ")}\n`;
      md += `- Банить: ${(m.ban || []).map((p) => `${mapName(p.map)} (${pct(p.win_rate, 0)} побед)`).join(", ")}\n`;
    }
    md += "\n### План на 10 матчей\n";
    const blocks = ["1–3", "4–6", "7–10"];
    w.slice(0, 3).forEach((x, i) => { md += `- Матчи ${blocks[i]}: главный фокус «${x.label.replace(/^Относительно слабее: /, "")}».\n`; });
    md += "- После 10 матчей открой «Сравнение → Два периода» и проверь, что изменилось.\n";
    return md;
  }

  function renderReport(r) {
    const ins = r.insights || {};
    const score = App.parseScore(r.advice);
    const m = ins.maps || {};
    document.title = `ИИ-разбор ${r.nickname} · FaceitStats`;
    root.innerHTML = `
      <div class="page-title">
        <div>
          <div class="eyebrow">ИИ-инсайты</div>
          <h1>Разбор игрока <a href="/player/${encodeURIComponent(r.nickname)}" style="color:var(--orange)">${esc(r.nickname)}</a></h1>
          <div class="filter-chips" style="margin-top:10px">
            <span class="chip orange">${esc(App.describeFilter(r.filter || {}))}</span>
            <span class="chip">${esc(fmtDate(r.created, true))}</span>
            ${r.model ? `<span class="chip">${esc(r.model)}${r.cached ? " · из кэша" : ""}</span>` : ""}
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn" data-again>${I.refresh} Спросить снова</button>
          <a class="btn" href="/ai">Все разборы</a>
        </div>
      </div>

      ${r.question ? `<div class="card" style="margin-bottom:16px"><div class="muted" style="font-size:12px;text-transform:uppercase;letter-spacing:.1em;font-weight:700">Вопрос</div><div style="font-size:17px;margin-top:4px">${esc(r.question)}</div></div>` : ""}

      ${r.error ? `<div class="notice" style="margin-bottom:16px">${I.warn}<div><b>ИИ сейчас недоступен:</b> ${esc(r.error)}
        Ниже рекомендации, собранные по правилам из статистики.</div></div>` : ""}

      <div class="grid grid-3">
        <div class="span-2 stack" style="gap:16px">
          <div class="report-section">
            <div style="display:flex;gap:20px;align-items:center;margin-bottom:${score != null ? 18 : 0}px">
              ${score != null ? scoreRing(score) : ""}
              <div>
                <h2 style="margin-bottom:6px">${r.error ? "Рекомендации по правилам" : "Ответ ИИ-тренера"}</h2>
                <div class="sub" style="font-size:14px">${r.error ? "На основе сравнения с нормой уровня." : "Опирается только на цифры из вашей статистики."}</div>
              </div>
            </div>
            <div class="md"${r.error ? "" : " data-no-i18n"}>${App.md(App.prettyMaps(r.error ? ruleBasedPlan(ins) : r.advice))}</div>
          </div>
          ${App.trainingBlock(ins.training)}
        </div>
        <div class="stack" style="gap:16px">
          <div class="card">
            <div class="card-head"><h2 style="color:var(--good)">▲ Сильные стороны</h2></div>
            <div class="stack">${(ins.strengths || []).map((s) => insightCard(s, "strength")).join("") || '<p class="muted" style="margin:0">Выше нормы ничего не нашлось.</p>'}</div>
          </div>
          <div class="card">
            <div class="card-head"><h2 style="color:var(--bad)">▼ Зоны роста</h2></div>
            <div class="stack">${(ins.weaknesses || []).map((s) => insightCard(s, "weakness")).join("") || '<p class="muted" style="margin:0">Мало данных.</p>'}</div>
          </div>
          <div class="card">
            <div class="card-head"><h2>Карты</h2></div>
            ${m.enough_data ? `
              <div class="filter-chips">${(m.pick || []).map((p) => `<span class="tag good">брать ${esc(mapName(p.map))} · ${pct(p.win_rate, 0)}</span>`).join("")}
              ${(m.ban || []).map((p) => `<span class="tag bad">банить ${esc(mapName(p.map))} · ${pct(p.win_rate, 0)}</span>`).join("")}</div>
              <p class="sub" style="font-size:13px;margin:10px 0 0">${esc(App.prettyMaps(m.note))}</p>` : `<p class="muted" style="margin:0">${esc(App.prettyMaps(m.note || "Мало данных по картам."))}</p>`}
          </div>
          ${(ins.roles || []).length ? `<div class="card"><div class="card-head"><h2>Роль</h2></div>${ins.roles.map((s) => insightCard(s, "role")).join("")}</div>` : ""}
          <a class="btn" href="/player/${encodeURIComponent(r.nickname)}/insights${App.filterQuery(r.filter || {})}">${I.target} Все показатели против нормы</a>
        </div>
      </div>`;

    root.querySelector("[data-again]").addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      btn.innerHTML = `${I.refresh} Думаю…`;
      try {
        const next = await App.askAI(r.nickname, r.question, r.filter || {});
        location.href = "/ai?id=" + next.id;
      } catch (err) {
        App.toast(App.friendlyError(err), true);
        btn.disabled = false;
        btn.innerHTML = `${I.refresh} Спросить снова`;
      }
    });
  }

  function renderList() {
    const list = App.reports.all();
    const last = App.lastNick();
    root.innerHTML = `
      <div class="page-title"><div><div class="eyebrow">ИИ-инсайты</div><h1>Разборы от ИИ-тренера</h1>
        <p class="sub" style="margin:8px 0 0">Задайте вопрос ассистенту: ответ можно открыть здесь с инсайтами и рекомендациями.</p></div></div>
      <form class="filters" id="ask" autocomplete="off">
        <div class="field" style="min-width:160px"><label>Игрок</label><input class="input" name="nick" value="${esc(last)}" placeholder="Ник" required></div>
        <div class="field" style="flex:2;min-width:220px"><label>Вопрос (необязательно)</label><input class="input" name="q" maxlength="500" placeholder="Например: почему я проигрываю на Ancient?"></div>
        <div class="field"><label>Матчей</label>
          <select class="select" name="last_n"><option value="20">20</option><option value="50" selected>50</option><option value="100">100</option><option value="">Все</option></select></div>
        <button class="btn btn-primary" style="align-self:flex-end">${I.spark} Получить разбор</button>
      </form>
      <section class="section">
        <h2 style="margin-bottom:12px">Сохранённые разборы</h2>
        <div class="report-list">
          ${list.length ? list.map((r) => `
            <a href="/ai?id=${encodeURIComponent(r.id)}">
              ${r.error ? '<span class="tag orange">по правилам</span>' : '<span class="tag good">ИИ</span>'}
              <b>${esc(r.nickname)}</b>
              <span class="q muted">${esc(r.question || "Полный разбор")} · ${esc(App.describeFilter(r.filter || {}))}</span>
              <span class="muted" style="font-size:12px">${esc(fmtDate(r.created, true))}</span>
            </a>`).join("") : `<div class="state" style="padding:40px"><h3>Пока пусто</h3><p>Разборы хранятся в этом браузере.</p></div>`}
        </div>
      </section>`;

    root.querySelector("#ask").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = e.target;
      const btn = f.querySelector("button");
      btn.disabled = true;
      btn.innerHTML = `${I.spark} Анализирую…`;
      try {
        App.setLastNick(f.nick.value.trim());
        const r = await App.askAI(f.nick.value.trim(), f.q.value.trim(), { last_n: f.last_n.value });
        location.href = "/ai?id=" + r.id;
      } catch (err) {
        App.toast(App.friendlyError(err), true);
        btn.disabled = false;
        btn.innerHTML = `${I.spark} Получить разбор`;
      }
    });
  }

  if (id) {
    const r = App.reports.get(id);
    if (r) renderReport(r);
    else root.innerHTML = `<div class="state"><h3>Разбор не найден</h3><p>Разборы хранятся в браузере, где их создали.</p><a class="btn btn-primary" href="/ai">Все разборы</a></div>`;
  } else renderList();
})();
