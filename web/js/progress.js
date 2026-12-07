/* Прогресс: цели по показателям, дневник тренировок, нормы своего уровня. */
(function () {
  const { esc, fmt, fmtDate, levelBadge, api, toast, isNum, icons: I } = App;
  App.renderHeader("progress");
  App.initAssistant();

  const root = document.getElementById("app");
  const enc = encodeURIComponent;
  const label = (k) => App.metricLabel(k);
  const val = (k, v) => App.metricValue(k, v);
  const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const weekLabel = (iso) => { const [, m, d] = iso.split("-"); return `${d}.${m}`; };

  const VERDICT = {
    helped: ["good", "▲ помогло"],
    hurt: ["bad", "▼ стало хуже"],
    no_change: ["norm", "без изменений"],
    too_early: ["orange", "мало матчей после"],
    no_before: ["norm", "нет матчей до"],
  };
  const NORM_TAG = {
    above: '<span class="tag good">▲ выше нормы</span>',
    below: '<span class="tag bad">▼ ниже нормы</span>',
    normal: '<span class="tag norm">на уровне</span>',
  };

  let activities = [];
  const actName = (id) => { const a = activities.find((x) => x.id === id); return a ? (App.lang === "en" ? a.en : a.ru) : id; };

  // ---------- каркас ----------

  function frame(me) {
    const nick = me.faceit_nickname;
    root.innerHTML = `
      <div class="page-title">
        <div><div class="eyebrow">Прогресс</div><h1>Цели и тренировки</h1>
          <p class="sub" style="margin:8px 0 0">${nick
            ? `Считается по матчам <a class="link" href="/player/${enc(nick)}">${esc(nick)}</a>. Видно только вам.`
            : "Укажите свой ник FACEIT, чтобы считать цели и нормы."}</p></div>
        <nav class="seg progress-tabs">
          <a href="#goals">Цели</a><a href="#journal">Дневник</a><a href="#level">Мой уровень</a>
        </nav>
      </div>
      ${nick ? "" : `<section class="card section">
        <div class="card-head"><h2>Мой ник на FACEIT</h2></div>
        <form class="inline-form" data-nick autocomplete="off">
          <input class="input" name="nick" maxlength="40" placeholder="Ваш ник на FACEIT" required>
          <button class="btn btn-primary">Сохранить</button>
        </form>
        <p class="muted hint">Цели и нормы уровня считаются по матчам этого ника. Дневник можно вести и без него.</p>
      </section>`}
      <section class="section" id="goals"><div class="skeleton" style="height:220px"></div></section>
      <section class="section" id="journal"><div class="skeleton" style="height:260px"></div></section>
      <section class="section" id="level"><div class="skeleton" style="height:260px"></div></section>`;

    const form = root.querySelector("[data-nick]");
    if (form) form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const value = e.target.nick.value.trim();
      try {
        await api("/api/me", { method: "PATCH", body: { faceit_nickname: value } });
        App.setLastNick(value);
        toast("Сохранено");
        boot();
      } catch (err) { toast(App.friendlyError(err), true); }
    });
  }

  // ---------- цели ----------

  function goalCard(g) {
    const pct = isNum(g.progress) ? g.progress : 0;
    const status = g.archived ? '<span class="tag norm">в архиве</span>'
      : g.reached ? '<span class="tag good">✓ цель достигнута</span>'
      : g.deadline ? `<span class="tag orange">до ${esc(fmtDate(g.deadline))}</span>` : "";
    const startTxt = isNum(g.start_value) ? `старт ${esc(val(g.metric, g.start_value))} · ` : "";
    return `<div class="card goal-card${g.reached ? " done" : ""}" data-goal="${g.id}">
      <div class="card-head"><h2>${esc(label(g.metric))}</h2>${status}</div>
      <div class="goal-main">
        <div class="goal-now"><div class="v">${esc(val(g.metric, g.current))}</div>
          <small>сейчас, последние ${g.window} матчей</small></div>
        <div class="goal-target"><div class="v">${esc(val(g.metric, g.target))}</div><small>цель</small></div>
      </div>
      <div class="usage-bar goal-bar"><i style="width:${pct}%"></i></div>
      <div class="goal-meta"><small>${startTxt}пройдено ${fmt(pct, 0)}%</small>
        <small>с ${esc(fmtDate(g.created_at))}</small></div>
      <div class="chart goal-chart" data-chart="${g.id}"></div>
      <div class="goal-actions">
        <form class="goal-edit" data-edit hidden>
          <input class="input" name="target" type="number" step="any" value="${esc(g.target)}" aria-label="Новая цель">
          <button class="btn btn-sm btn-primary">OK</button>
        </form>
        <button class="btn btn-sm" data-act="edit">Изменить</button>
        <button class="btn btn-sm" data-act="archive">${g.archived ? "Вернуть" : "В архив"}</button>
        <button class="icon-btn" data-act="delete" title="Удалить цель">${I.trash}</button>
      </div>
    </div>`;
  }

  function goalForm(d) {
    const opts = d.metrics.map((m) => `<option value="${esc(m.metric)}">${esc(label(m.metric))}</option>`).join("");
    return `<div class="card goal-new">
      <div class="card-head"><h2>${I.target} Новая цель</h2><span class="hint">до ${d.max_goals} целей</span></div>
      <form class="stack-form" data-goal-form autocomplete="off">
        <div class="field"><label>Показатель</label><select class="select" name="metric">${opts}</select></div>
        <div class="goal-now-hint muted" data-now></div>
        <div class="field"><label>Цель</label><input class="input" name="target" type="number" step="any" required></div>
        <div class="field"><label>Срок (необязательно)</label><input class="input" name="deadline" type="date" min="${today()}"></div>
        <button class="btn btn-primary">Поставить цель</button>
      </form>
    </div>`;
  }

  async function loadGoals(showArchived) {
    const host = document.getElementById("goals");
    let d;
    try {
      d = await api("/api/me/goals" + (showArchived ? "?archived=true" : ""));
    } catch (e) { host.innerHTML = App.errorState(e, () => loadGoals(showArchived)); return; }
    const hasNick = !!d.nickname;
    host.innerHTML = `
      <div class="section-head"><h2>Цели по показателям</h2>
        <label class="check"><input type="checkbox" data-archived ${showArchived ? "checked" : ""}> архив</label></div>
      <div class="grid grid-3 goals-grid">
        ${d.goals.map(goalCard).join("")}
        ${hasNick ? goalForm(d) : `<div class="card state" style="padding:30px"><h3>Нужен ник FACEIT</h3><p>Укажите его выше, чтобы ставить цели.</p></div>`}
      </div>`;

    d.goals.forEach((g) => {
      const el = host.querySelector(`[data-chart="${g.id}"]`);
      const values = g.weeks.map((w) => w.value);
      if (!values.some(isNum)) { el.innerHTML = `<small class="goal-empty">Нет матчей за 12 недель</small>`; return; }
      App.lineChart(el, {
        height: 130,
        series: [{ name: label(g.metric), color: "#ff5500", values, dots: true,
          dotColor: (i) => (g.weeks[i].after_start ? "#ff5500" : "#55555f") }],
        labels: g.weeks.map((w) => weekLabel(w.week)),
        ref: g.target, refLabel: "цель",
        format: (v) => val(g.metric, v),
        tipTitle: (i) => `Неделя с ${weekLabel(g.weeks[i].week)} · матчей: ${g.weeks[i].matches}`,
      });
    });

    host.querySelector("[data-archived]").addEventListener("change", (e) => loadGoals(e.target.checked));

    const form = host.querySelector("[data-goal-form]");
    if (form) {
      const now = form.querySelector("[data-now]");
      const showNow = () => {
        const m = form.metric.value;
        const meta = d.metrics.find((x) => x.metric === m) || {};
        const cur = d.current[m];
        now.innerHTML = isNum(cur) ? `Сейчас: <b>${esc(val(m, cur))}</b> за последние ${meta.window} матчей` : "Пока нет данных по этому показателю";
        form.target.min = meta.min; form.target.max = meta.max;
        form.target.placeholder = isNum(cur) ? `например ${val(m, cur * 1.1).replace("%", "")}` : "";
      };
      form.metric.addEventListener("change", showNow);
      showNow();
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const btn = form.querySelector("button");
        btn.disabled = true;
        try {
          await api("/api/me/goals", { method: "POST", body: {
            metric: form.metric.value, target: Number(form.target.value.replace(",", ".")),
            deadline: form.deadline.value || null } });
          toast("Цель поставлена");
          loadGoals(showArchived);
        } catch (err) { toast(App.friendlyError(err), true); btn.disabled = false; }
      });
    }

    host.querySelectorAll("[data-goal]").forEach((card) => {
      const id = card.dataset.goal;
      const g = d.goals.find((x) => String(x.id) === id);
      const edit = card.querySelector("[data-edit]");
      card.addEventListener("click", async (e) => {
        const act = e.target.closest("[data-act]");
        if (!act) return;
        try {
          if (act.dataset.act === "edit") { edit.hidden = !edit.hidden; return; }
          if (act.dataset.act === "archive") {
            await api(`/api/me/goals/${id}`, { method: "PATCH", body: { archived: !g.archived } });
          } else if (act.dataset.act === "delete") {
            if (!confirm("Удалить цель?")) return;
            await api(`/api/me/goals/${id}`, { method: "DELETE" });
          }
          loadGoals(showArchived);
        } catch (err) { toast(App.friendlyError(err), true); }
      });
      edit.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          await api(`/api/me/goals/${id}`, { method: "PATCH", body: { target: Number(edit.target.value.replace(",", ".")) } });
          loadGoals(showArchived);
        } catch (err) { toast(App.friendlyError(err), true); }
      });
    });
  }

  // ---------- дневник ----------

  function effectBlock(a, title) {
    const [kind, text] = VERDICT[a.verdict] || ["norm", a.verdict];
    const rows = a.metrics.map((m) => {
      const arrow = m.change === "better" ? '<span class="up">▲</span>' : m.change === "worse" ? '<span class="down">▼</span>' : '<span class="flat">•</span>';
      return `<div class="effect-metric"><span class="name">${esc(label(m.metric))}</span>
        <span class="val">${esc(val(m.metric, m.before))} → <b>${esc(val(m.metric, m.after))}</b> ${arrow}</span></div>`;
    }).join("");
    return `<div class="effect">
      <div class="effect-head"><h3>${esc(title)}</h3><span class="tag ${kind}">${text}</span></div>
      <small>${fmt(a.minutes, 0)} мин · ${a.sessions} трен. с ${esc(fmtDate(a.since))} ·
        матчей до: ${a.before_matches}, после: ${a.after_matches}</small>
      <div class="effect-metrics">${rows}</div>
    </div>`;
  }

  function entryRow(e) {
    return `<div class="entry-row">
      <span class="tag orange">${esc(actName(e.activity))}</span>
      <div class="entry-text"><b>${fmt(e.minutes, 0)} мин</b> · ${esc(fmtDate(e.day))}
        ${e.note ? `<div class="muted entry-note" data-no-i18n>${esc(e.note)}</div>` : ""}</div>
      <button class="icon-btn" data-del="${e.id}" title="Удалить запись">${I.trash}</button>
    </div>`;
  }

  async function loadJournal() {
    const host = document.getElementById("journal");
    let d;
    try { d = await api("/api/me/training"); }
    catch (e) { host.innerHTML = App.errorState(e, loadJournal); return; }
    activities = d.activities;
    const opts = activities.map((a) => `<option value="${esc(a.id)}">${esc(App.lang === "en" ? a.en : a.ru)}</option>`).join("");
    const eff = d.effect;
    const effHtml = !d.nickname ? `<p class="sub">Укажите ник FACEIT, и сайт сравнит матчи до и после тренировок.</p>`
      : !eff ? `<p class="sub">Добавьте первую тренировку: сайт сравнит показатели матчей до и после неё.</p>`
      : `${eff.overall ? effectBlock(eff.overall, "Все тренировки") : ""}${eff.activities.map((a) => effectBlock(a, actName(a.activity))).join("")}
         <small class="hint">«До» — ${20} матчей перед первой тренировкой вида, «после» — все матчи с этого дня, за последние ${eff.days} дней. Изменения меньше 5% (или 3 п.п.) считаются шумом.</small>`;

    host.innerHTML = `
      <div class="section-head"><h2>Дневник тренировок</h2></div>
      <div class="grid grid-2">
        <div class="card">
          <div class="card-head"><h2>Добавить тренировку</h2></div>
          <form class="journal-form" data-journal autocomplete="off">
            <div class="field"><label>Дата</label><input class="input" type="date" name="day" value="${today()}" max="${today()}" required></div>
            <div class="field"><label>Что тренировал</label><select class="select" name="activity">${opts}</select></div>
            <div class="field"><label>Минут</label><input class="input" type="number" name="minutes" min="5" max="600" value="30" required></div>
            <div class="field span-all"><label>Заметка (необязательно)</label><input class="input" name="note" maxlength="300" placeholder="например: HSDM, только дигл"></div>
            <button class="btn btn-primary span-all">Записать</button>
          </form>
          <div class="chart journal-chart" data-minutes></div>
          <div class="entries">${d.entries.length ? d.entries.slice(0, 30).map(entryRow).join("") : '<small>Записей пока нет</small>'}</div>
        </div>
        <div class="card">
          <div class="card-head"><h2>${I.chart} Помогло ли?</h2><span class="hint">матчи до и после</span></div>
          <div class="stack">${effHtml}</div>
        </div>
      </div>`;

    const mins = d.weekly_minutes;
    if (mins.some((w) => w.minutes > 0)) {
      App.barChart(host.querySelector("[data-minutes]"), {
        height: 150, categories: mins.map((w) => weekLabel(w.week)),
        series: [{ name: "Минут тренировок", color: "#ff5500", values: mins.map((w) => w.minutes) }],
        format: (v) => fmt(v, 0),
      });
    }

    host.querySelector("[data-journal]").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = e.target;
      const btn = f.querySelector("button");
      btn.disabled = true;
      try {
        await api("/api/me/training", { method: "POST", body: {
          day: f.day.value, activity: f.activity.value, minutes: Number(f.minutes.value), note: f.note.value || null } });
        toast("Тренировка записана");
        loadJournal();
      } catch (err) { toast(App.friendlyError(err), true); btn.disabled = false; }
    });
    host.querySelector(".entries").addEventListener("click", async (e) => {
      const b = e.target.closest("[data-del]");
      if (!b) return;
      try {
        await api(`/api/me/training/${b.dataset.del}`, { method: "DELETE" });
        loadJournal();
      } catch (err) { toast(App.friendlyError(err), true); }
    });
  }

  // ---------- нормы уровня ----------

  function normRow(m) {
    if (!isNum(m.norm)) {
      return `<div class="bench"><span class="name">${esc(label(m.metric))}</span>
        <small>мало матчей уровня с этим показателем</small><span class="val">${esc(val(m.metric, m.value))}</span><span class="tagc"></span></div>`;
    }
    const lo = Math.min(m.p25, m.value ?? m.p25), hi = Math.max(m.p75, m.value ?? m.p75);
    const pad = (hi - lo) * 0.25 || 1;
    const x0 = lo - pad, x1 = hi + pad;
    const pos = (v) => ((v - x0) / (x1 - x0)) * 100;
    const word = m.verdict === "above" ? "ты выше" : m.verdict === "below" ? "ты ниже" : "ты на уровне";
    const tip = `Норма уровня ${val(m.metric, m.norm)}, у половины матчей от ${val(m.metric, m.p25)} до ${val(m.metric, m.p75)}`;
    return `<div class="bench norm-row" title="${esc(tip)}">
      <span class="name">${esc(label(m.metric))}<small>норма ${esc(val(m.metric, m.norm))} · ${word}</small></span>
      <div class="bench-track">
        <div class="rail"></div>
        <div class="norm-zone" style="left:${pos(m.p25)}%;width:${pos(m.p75) - pos(m.p25)}%"></div>
        <div class="avg" style="left:${pos(m.norm)}%"></div>
        ${isNum(m.value) ? `<div class="me ${m.verdict}" style="left:${pos(m.value)}%"></div>` : ""}
      </div>
      <span class="val">${esc(val(m.metric, m.value))}</span>
      <span class="tagc">${NORM_TAG[m.verdict] || ""}</span>
    </div>`;
  }

  function normsHtml(d) {
    const rows = d.metrics.filter((m) => isNum(m.norm));
    const below = rows.filter((m) => m.verdict === "below");
    const above = rows.filter((m) => m.verdict === "above");
    const summary = (items, word) => items.slice(0, 3).map((m) =>
      `для твоего уровня норма ${label(m.metric)} ${val(m.metric, m.norm)}, у тебя ${val(m.metric, m.value)} — ${word}`).join("; ");
    return `
      <div class="grid grid-3 norm-kpis">
        <div class="card stat-tile"><small>Твой уровень</small><div class="big">${levelBadge(d.skill_level)} ${fmt(d.elo, 0)}<small> ELO</small></div></div>
        <div class="card stat-tile"><small>Матчей игроков уровня</small><div class="big">${fmt(d.samples, 0)}</div>
          <small>${fmt(d.players, 0)} игроков, за полгода</small></div>
        <div class="card stat-tile"><small>Выше / ниже нормы</small>
          <div class="big"><span class="up">${above.length}</span> / <span class="down">${below.length}</span></div>
          <small>по ${rows.length} показателям</small></div>
      </div>
      ${below.length ? `<p class="norm-summary bad-text">${esc(summary(below, "ниже"))}.</p>` : ""}
      ${above.length ? `<p class="norm-summary good-text">${esc(summary(above, "выше"))}.</p>` : ""}
      <div class="card section-tight">
        <div class="card-head"><h2>Ты против своего уровня</h2>
          <span class="hint">последние ${d.player_matches} матчей · серая зона — половина матчей уровня</span></div>
        ${d.metrics.map(normRow).join("")}
      </div>`;
  }

  let autoRefreshed = false;

  async function loadLevel(refresh) {
    const host = document.getElementById("level");
    const head = `<div class="section-head"><h2>Сравнение с игроками своего уровня ELO</h2>
      <button class="btn btn-sm" data-refresh>${I.refresh} Обновить нормы</button></div>`;
    if (refresh) host.innerHTML = head + `<div class="state"><div class="loader"></div><h3>Загружаем игроков из ваших матчей…</h3>
      <p>До 15 последних матчей через FACEIT Data API, обычно 10–20 секунд.</p>${App.since()}</div>`;
    let d;
    try {
      d = await api("/api/me/level-norms" + (refresh ? "/refresh" : ""), { method: refresh ? "POST" : "GET" });
    } catch (e) {
      if (e.status === 409 && !refresh) {
        host.innerHTML = `<div class="section-head"><h2>Сравнение с игроками своего уровня ELO</h2></div>
          <div class="card state"><h3>Нужен ник FACEIT</h3><p>${esc(e.message)}</p></div>`;
        return;
      }
      if (refresh) { toast(App.friendlyError(e), true); return loadLevel(false); }
      host.innerHTML = head + App.errorState(e, () => loadLevel(false));
      return;
    }
    if (refresh && d.refreshed) toast(`Добавлено игроков-матчей: ${d.refreshed.samples_added}`);
    host.innerHTML = head + (d.enough ? normsHtml(d) : `<div class="card state"><h3>Мало данных для уровня ${esc(d.skill_level ?? "")}</h3>
        <p>Нормы считаются по игрокам того же уровня из ваших матчей. Сейчас матчей: ${fmt(d.samples, 0)}, нужно от 30.
        Нажмите «Обновить нормы»: сайт загрузит игроков из ваших последних матчей.</p></div>`)
      + (d.pending_matches ? `<small class="hint norm-pending">Ещё не разобрано ваших матчей за полгода: ${d.pending_matches}${d.pending_matches >= 40 ? "+" : ""}. «Обновить нормы» берёт до 15 за раз.</small>` : "");
    host.querySelector("[data-refresh]").addEventListener("click", () => loadLevel(true));
    // первый заход: данных мало, а матчи есть — догружаем один раз сами
    if (!refresh && !d.enough && d.pending_matches && !autoRefreshed) { autoRefreshed = true; loadLevel(true); }
  }

  // ---------- старт ----------

  function boot() {
    App.authReady.then((user) => {
      if (!user) { location.replace(App.loginUrl()); return; }
      api("/api/auth/me").then((r) => {
        const me = r.user || user;
        frame(me);
        loadGoals(false);
        loadJournal();
        loadLevel(false);
      }).catch((e) => { root.innerHTML = App.errorState(e, boot); });
    });
  }

  root.innerHTML = `<div class="skeleton" style="height:90px;margin-top:20px"></div>`;
  boot();
})();
