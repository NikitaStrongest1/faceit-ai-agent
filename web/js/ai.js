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

  // ---------- наглядный разбор (структурированный ответ ИИ) ----------

  /** Шкалы «показатель против нормы»: от центра вправо лучше нормы, влево хуже. */
  function ratingBars(ratings, keys) {
    // показатели, выбранные ИИ для ответа, иначе 8 сильнее всего отклонённых от нормы
    const only = (keys || []).filter((k) => (ratings || {})[k]);
    const rows = Object.entries(ratings || {})
      .filter(([k]) => (only.length ? only.includes(k) : k !== "sniper_kill_share"))
      .sort((a, b) => Math.abs(b[1].score) - Math.abs(a[1].score)).slice(0, 8)
      .sort((a, b) => b[1].score - a[1].score);
    if (!rows.length) return '<p class="muted" style="margin:0">Мало данных.</p>';
    return `<div class="dev-bars">${rows.map(([k, r]) => {
      const v = Math.max(-1.5, Math.min(1.5, r.score));
      const w = (Math.abs(v) / 1.5) * 50;
      const cls = r.level === "above" ? "good" : r.level === "below" ? "bad" : "norm";
      const b = r.benchmark || {};
      const tip = `Норма уровня: ${App.metricValue(k, b.p25)} – ${App.metricValue(k, b.p75)}`;
      return `<div class="dev-row" title="${esc(tip)}">
        <span class="name">${esc(App.metricLabel(k))}</span>
        <div class="dev-track"><i class="mid"></i><i class="bar ${cls}" style="${v >= 0 ? "left:50%" : `left:${50 - w}%`};width:${Math.max(w, 1.5)}%"></i></div>
        <span class="val ${cls}">${esc(App.metricValue(k, r.value))}</span></div>`;
    }).join("")}</div>
    <div class="dev-row dev-legend muted"><span></span><div><span>← хуже нормы</span><span>норма</span><span>лучше нормы →</span></div><span></span></div>`;
  }

  /** Win rate по картам: полоса до 100%, отметка 50%, брать/банить. */
  function mapBars(maps, ai) {
    const pick = new Set((ai && ai.pick) || []), ban = new Set((ai && ai.ban) || []);
    const list = (maps || []).filter((m) => (m.matches || 0) >= 3)
      .sort((a, b) => (b.matches || 0) - (a.matches || 0)).slice(0, 8);
    if (!list.length) return '<p class="muted" style="margin:0">Мало данных по картам.</p>';
    return `<div class="map-bars">${list.map((m) => {
      const wr = m.win_rate || 0;
      const tag = pick.has(m.map) ? '<span class="tag good">брать</span>' : ban.has(m.map) ? '<span class="tag bad">банить</span>' : "";
      return `<div class="map-row">
        <span class="name">${esc(mapName(m.map))} ${tag}</span>
        <div class="wr-track"><i class="fill ${wr >= 50 ? "good" : "bad"}" style="width:${wr}%"></i><i class="half"></i></div>
        <span class="val">${pct(wr, 0)} <small class="muted">· ${m.matches}</small></span></div>`;
    }).join("")}</div>
    ${ai && ai.note ? `<p class="sub" style="font-size:13px;margin:12px 0 0" data-no-i18n>${esc(App.prettyMaps(ai.note))}</p>` : ""}`;
  }

  function metricChip(ratings, metric) {
    const r = (ratings || {})[metric];
    if (!r) return "";
    const cls = r.level === "above" ? "good" : r.level === "below" ? "bad" : "norm";
    return `<span class="tag ${cls}">${esc(App.metricLabel(metric))}: ${esc(App.metricValue(metric, r.value))}</span>`;
  }

  function planList(r) {
    const done = new Set(r.done || []);
    return `<div class="plan">${(r.report.plan || []).map((p, i) => `
      <label class="plan-item${done.has(i) ? " done" : ""}"><input type="checkbox" data-plan="${i}"${done.has(i) ? " checked" : ""}>
        <span data-no-i18n>${esc(p)}</span></label>`).join("")}</div>`;
  }

  /** Сильные стороны и зоны роста от ИИ; пустые блоки (не по теме вопроса) не показываем. */
  function strengthsAndWeaknesses(rep, ratings) {
    const st = rep.strengths || [], wk = rep.weaknesses || [];
    if (!st.length && !wk.length) return "";
    const s = st.length ? `<div class="card">
          <div class="card-head"><h2 style="color:var(--good)">▲ Сильные стороны</h2></div>
          <div class="stack">${st.map((x) => `
            <div class="insight strength"><h3 data-no-i18n>${esc(x.title)}</h3>
              <p data-no-i18n>${esc(x.note)}</p>
              <div class="metrics">${metricChip(ratings, x.metric)}</div></div>`).join("")}</div></div>` : "";
    const w = wk.length ? `<div class="card">
          <div class="card-head"><h2 style="color:var(--bad)">▼ Зоны роста</h2></div>
          <div class="stack">${wk.map((x) => `
            <div class="insight weakness"><h3 data-no-i18n>${esc(x.title)}</h3>
              <p data-no-i18n>${esc(x.problem)}</p>
              <ul class="tips" data-no-i18n>${(x.tips || []).slice(0, 2).map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
              <div class="metrics">${metricChip(ratings, x.metric)}</div></div>`).join("")}</div></div>` : "";
    return `<div class="grid ${s && w ? "grid-2" : ""} section">${s}${w}</div>`;
  }

  /** Графики: показатели (только нужные ответу) и карты (если ИИ говорит о картах или это полный разбор). */
  function chartsRow(r, rep, ratings) {
    const m = rep.maps || {};
    const showMaps = !r.question || (m.pick || []).length || (m.ban || []).length || m.note;
    const showBars = !r.question || (rep.metrics || []).some((k) => ratings[k]);
    const a = showBars ? `<div class="card"><div class="card-head"><h2>Показатели против нормы</h2></div>${ratingBars(ratings, rep.metrics)}</div>` : "";
    const b = showMaps ? `<div class="card"><div class="card-head"><h2>Карты: процент побед</h2></div>${mapBars(r.map_stats, m)}</div>` : "";
    if (!a && !b) return "";
    return `<div class="grid ${a && b ? "grid-2" : ""} section">${a}${b}</div>`;
  }

  function visualReport(r) {
    const rep = r.report, ins = r.insights || {}, ratings = ins.ratings || {};
    const score = typeof rep.score === "number" ? Math.max(0, Math.min(10, rep.score)) : null;
    return `
      <div class="card ai-hero">
        ${score != null ? scoreRing(score) : ""}
        <div class="ai-hero-text">
          <div class="eyebrow">Вердикт ИИ-тренера</div>
          <div class="verdict" data-no-i18n>${esc(rep.verdict || "")}</div>
          ${rep.answer ? `<div class="answer" data-no-i18n>${esc(rep.answer)}</div>` : ""}
        </div>
      </div>

      ${strengthsAndWeaknesses(rep, ratings)}

      ${chartsRow(r, rep, ratings)}

      <div class="section">${App.trainingBlock(ins.training, rep.training, { warmup: rep.warmup, onlyAI: !!r.question })}</div>

      ${(rep.plan || []).length ? `<div class="card section">
        <div class="card-head"><h2>План на 10 матчей</h2><span class="muted" style="font-size:13px">отмечай, что сделал</span></div>
        ${planList(r)}
      </div>` : ""}`;
  }

  function classicReport(r, ins, m, score) {
    return `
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
          <button class="btn btn-ghost" data-delete title="Удалить разбор">${I.trash}</button>
        </div>
      </div>

      ${r.question ? `<div class="card" style="margin-bottom:16px"><div class="muted" style="font-size:12px;text-transform:uppercase;letter-spacing:.1em;font-weight:700">Вопрос</div><div style="font-size:17px;margin-top:4px">${esc(r.question)}</div></div>` : ""}

      ${r.report ? visualReport(r) : ""}

      ${r.report ? "" : r.error ? `<div class="notice" style="margin-bottom:16px">${I.warn}<div><b>ИИ сейчас недоступен:</b> ${esc(r.error)}
        Ниже рекомендации, собранные по правилам из статистики.</div></div>` : ""}

      ${r.report ? "" : classicReport(r, ins, m, score)}`;

    root.querySelectorAll("[data-plan]").forEach((box) => box.addEventListener("change", () => {
      const done = new Set(r.done || []);
      const i = Number(box.dataset.plan);
      if (box.checked) done.add(i); else done.delete(i);
      r.done = [...done];
      box.closest(".plan-item").classList.toggle("done", box.checked);
      App.reports.setDone(r.id, r.done).catch((err) => App.toast(App.friendlyError(err), true));
    }));

    root.querySelector("[data-delete]").addEventListener("click", async () => {
      if (!confirm("Удалить этот разбор?")) return;
      try {
        await App.reports.remove(r.id);
        location.href = "/ai";
      } catch (err) { App.toast(App.friendlyError(err), true); }
    });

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

  function loginGate() {
    const legacy = App.reports.legacy().length;
    root.innerHTML = `
      <div class="page-title"><div><div class="eyebrow">ИИ-инсайты</div><h1>Разборы от ИИ-тренера</h1></div></div>
      <div class="card auth-gate">
        <div class="brand-mark big">${I.spark}</div>
        <h2>Войдите, чтобы пользоваться ИИ-тренером</h2>
        <p class="sub">Разборы сохраняются в личном кабинете: они доступны только вам и с любого устройства.
          ${legacy ? `<br>В этом браузере есть старые разборы (${legacy}): после входа они перенесутся в аккаунт.` : ""}</p>
        <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap">
          <a class="btn btn-primary" href="${App.loginUrl()}">Войти</a>
          <a class="btn" href="${App.loginUrl()}&mode=register">Зарегистрироваться</a>
        </div>
      </div>`;
  }

  function reportRow(r) {
    const score = Number(r.score);
    return `<div class="report-row">
      <a href="/ai?id=${encodeURIComponent(r.id)}">
        ${r.error ? '<span class="tag orange">по правилам</span>' : `<span class="tag good">ИИ${isFinite(score) && r.score != null ? " · " + fmt(score, score % 1 ? 1 : 0) + "/10" : ""}</span>`}
        <b>${esc(r.nickname)}</b>
        <span class="q muted">${esc(r.question || "Полный разбор")} · ${esc(App.describeFilter(r.filter || {}))}</span>
        <span class="muted" style="font-size:12px">${esc(fmtDate(r.created, true))}</span>
      </a>
      <button class="icon-btn" data-del="${esc(r.id)}" title="Удалить разбор">${I.trash}</button>
    </div>`;
  }

  async function renderList() {
    const last = App.lastNick();
    const usage = App.aiUsage;
    root.innerHTML = `
      <div class="page-title"><div><div class="eyebrow">ИИ-инсайты</div><h1>Разборы от ИИ-тренера</h1>
        <p class="sub" style="margin:8px 0 0">Задайте вопрос про свою игру в CS2: ответ сохранится в личном кабинете с инсайтами и рекомендациями.</p></div>
        ${usage ? `<span class="chip">Осталось сегодня: <b>${usage.left_today}</b> из ${usage.daily_limit}</span>` : ""}</div>
      <form class="filters" id="ask" autocomplete="off">
        <div class="field" style="min-width:160px"><label>Игрок</label><input class="input" name="nick" value="${esc(App.me.faceit_nickname || last)}" placeholder="Ник" required maxlength="40"></div>
        <div class="field" style="flex:2;min-width:220px"><label>Вопрос (необязательно)</label><input class="input" name="q" maxlength="500" placeholder="Например: почему я проигрываю на Ancient?"></div>
        <div class="field"><label>Матчей</label>
          <select class="select" name="last_n"><option value="20">20</option><option value="50" selected>50</option><option value="100">100</option><option value="">Все</option></select></div>
        <button class="btn btn-primary" style="align-self:flex-end">${I.spark} Получить разбор</button>
      </form>
      <div class="notice" id="refusal" hidden style="margin-top:12px"></div>
      <section class="section">
        <h2 style="margin-bottom:12px">Мои разборы</h2>
        <div class="report-list" id="reports">${'<div class="skeleton" style="height:56px"></div>'.repeat(3)}</div>
      </section>`;

    const host = root.querySelector("#reports");
    async function loadList() {
      try {
        const list = await App.reports.list();
        host.innerHTML = list.length ? list.map(reportRow).join("")
          : `<div class="state" style="padding:40px"><h3>Пока пусто</h3><p>Задайте первый вопрос: разборы хранятся в вашем аккаунте.</p></div>`;
      } catch (err) {
        host.innerHTML = `<div class="state" style="padding:40px"><h3>Не удалось загрузить</h3><p>${esc(App.friendlyError(err))}</p></div>`;
      }
    }
    host.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-del]");
      if (!btn || !confirm("Удалить этот разбор?")) return;
      try { await App.reports.remove(btn.dataset.del); btn.closest(".report-row").remove(); }
      catch (err) { App.toast(App.friendlyError(err), true); }
    });
    await loadList();

    root.querySelector("#ask").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = e.target;
      const btn = f.querySelector("button");
      btn.disabled = true;
      btn.innerHTML = `${I.spark} Анализирую…`;
      const refusal = root.querySelector("#refusal");
      refusal.hidden = true;
      try {
        App.setLastNick(f.nick.value.trim());
        const r = await App.askAI(f.nick.value.trim(), f.q.value.trim(), { last_n: f.last_n.value });
        location.href = "/ai?id=" + encodeURIComponent(r.id);
      } catch (err) {
        if (App.isRefusal(err)) {
          refusal.innerHTML = `${I.spark}<div>${esc(err.message)}</div>`;
          refusal.hidden = false;
        } else App.toast(App.friendlyError(err), true);
        btn.disabled = false;
        btn.innerHTML = `${I.spark} Получить разбор`;
      }
    });
  }

  async function boot() {
    root.innerHTML = `<div class="skeleton" style="height:120px;margin-top:20px"></div>`;
    const user = await App.authReady;
    if (!user) { loginGate(); return; }
    if (App.reports.legacy().length) {
      try {
        const n = await App.reports.importLegacy();
        if (n) App.toast(`Старые разборы из браузера перенесены в аккаунт: ${n}`);
      } catch (e) { /* попробуем при следующем входе */ }
    }
    if (!id) { renderList(); return; }
    try {
      const [r] = await Promise.all([
        App.reports.get(id),
        // карточки берём из актуального каталога (в сохранённом разборе может быть старая копия)
        api("/api/training/catalog").then((c) => { App.trainingCatalog = c; }).catch(() => {}),
      ]);
      renderReport(r);
    } catch (err) {
      root.innerHTML = `<div class="state"><h3>Разбор не найден</h3><p>${err.status === 404 ? "Такого разбора нет в вашем аккаунте." : esc(App.friendlyError(err))}</p><a class="btn btn-primary" href="/ai">Все разборы</a></div>`;
    }
  }

  boot();
})();
