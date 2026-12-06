(function () {
  const { esc, fmt, pct, fmtDate, mapName, api, isNum } = App;
  const nick = App.nickFromPath();
  App.renderHeader("matches");
  App.initAssistant();

  const root = document.getElementById("app");
  const PAGE = 25;
  let filters = App.readFilters();
  let rows = [];
  let result = "";   // "", "win", "loss"
  let sort = { key: "finished_at", dir: -1 };
  let page = 0;

  const COLS = [
    ["finished_at", "Дата"], ["map", "Карта"], ["score", "Счёт", 1], ["kills", "K", 1], ["deaths", "D", 1],
    ["assists", "A", 1], ["kd", "K/D", 1], ["adr", "ADR", 1], ["hs_percent", "HS%", 1],
    ["first_kills", "Первые убийства", 1], ["clutches", "Клатчи", 1], ["utility_damage", "Урон гранат", 1], ["mvps", "MVP", 1],
  ];

  async function boot() {
    root.innerHTML = App.loading("Загружаем матчи…");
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
    document.title = `${profile.nickname} · Матчи · FaceitStats`;
    App.setLastNick(profile.nickname);
    root.innerHTML = `
      ${App.playerHero(profile, "История матчей")}
      <div id="filters"></div>
      <div class="page-title" style="margin-top:0">
        <div class="seg" id="result">
          <button data-v="" class="on">Все</button><button data-v="win">Победы</button><button data-v="loss">Поражения</button>
        </div>
        <div id="summary" class="filter-chips"></div>
      </div>
      <div id="table"></div>`;
    App.bindSync(root, nick, boot);
    App.filterBar(document.getElementById("filters"), filters, {
      maps: maps.map((m) => m.map),
      onChange: (f) => { filters = f; App.writeFilters(f); load(); },
    });
    root.querySelectorAll("#result button").forEach((b) => b.addEventListener("click", () => {
      root.querySelectorAll("#result button").forEach((x) => x.classList.remove("on"));
      b.classList.add("on");
      result = b.dataset.v;
      page = 0;
      draw();
    }));
    load();
  }

  async function load() {
    const t = document.getElementById("table");
    t.style.opacity = ".5";
    try {
      rows = await api(`/api/players/${encodeURIComponent(nick)}/matches${App.filterQuery(filters)}`);
      rows.forEach((r) => {
        r.score = isNum(r.player_score) ? r.player_score - (r.opponent_score || 0) : null;
        r.clutches = (r.one_v_one_wins || 0) + (r.one_v_two_wins || 0);
      });
      page = 0;
      draw();
    } catch (e) {
      t.innerHTML = App.errorState(e, load);
    }
    t.style.opacity = "";
  }

  function draw() {
    const list = rows.filter((r) => !result || (result === "win" ? r.win : r.win === false));
    list.sort((a, b) => {
      const x = a[sort.key], y = b[sort.key];
      if (x == null) return 1;
      if (y == null) return -1;
      return (x > y ? 1 : x < y ? -1 : 0) * sort.dir;
    });

    const wins = list.filter((r) => r.win).length;
    const avg = (k) => {
      const v = list.map((r) => r[k]).filter(isNum);
      return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
    };
    document.getElementById("summary").innerHTML = `
      <span class="chip">${list.length} матчей</span>
      <span class="chip">${wins} W · ${list.length - wins} L</span>
      <span class="chip">ср. K/D ${fmt(avg("kd"))}</span>
      <span class="chip">ср. ADR ${fmt(avg("adr"), 1)}</span>
      <span class="chip">ср. HS ${pct(avg("hs_percent"))}</span>`;

    const t = document.getElementById("table");
    if (!list.length) {
      t.innerHTML = `<div class="state"><h3>Матчей нет</h3><p>По выбранным фильтрам ничего не найдено.</p></div>`;
      return;
    }
    const pages = Math.ceil(list.length / PAGE);
    page = Math.min(page, pages - 1);
    const slice = list.slice(page * PAGE, page * PAGE + PAGE);

    t.innerHTML = `
      <div class="table-wrap">
        <table class="data">
          <thead><tr>
            ${COLS.map(([k, l, num]) => `<th class="sortable ${num ? "num" : ""} ${sort.key === k ? "sorted" : ""}" data-k="${k}">${l}${sort.key === k ? (sort.dir > 0 ? " ↑" : " ↓") : ""}</th>`).join("")}
            <th></th>
          </tr></thead>
          <tbody>
            ${slice.map((r) => `
              <tr class="click ${r.win ? "win" : r.win === false ? "loss" : ""}" data-href="/player/${encodeURIComponent(nick)}/match/${encodeURIComponent(r.match_id)}" title="Открыть статистику матча">
                <td>${esc(fmtDate(r.finished_at, true))}</td>
                <td><b>${esc(mapName(r.map))}</b></td>
                <td class="num">${App.pill(`${r.player_score ?? "—"}:${r.opponent_score ?? "—"}`, r.win ? "good" : "bad")}</td>
                <td class="num">${fmt(r.kills, 0)}</td>
                <td class="num">${fmt(r.deaths, 0)}</td>
                <td class="num">${fmt(r.assists, 0)}</td>
                <td class="num">${App.pillBy(fmt(r.kd), r.kd, 1)}</td>
                <td class="num">${fmt(r.adr, 1)}</td>
                <td class="num">${pct(r.hs_percent, 0)}</td>
                <td class="num">${fmt(r.first_kills, 0)}</td>
                <td class="num">${r.clutches ? `${r.clutches}` : "—"}</td>
                <td class="num">${fmt(r.utility_damage, 0)}</td>
                <td class="num">${fmt(r.mvps, 0)}</td>
                <td><a class="btn btn-sm btn-ghost" data-ext target="_blank" rel="noopener" href="https://www.faceit.com/ru/cs2/room/${encodeURIComponent(r.match_id)}" title="Открыть матч на FACEIT">${App.icons.open}</a></td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>
      <div class="pager">
        <span class="muted">Показано ${page * PAGE + 1}–${page * PAGE + slice.length} из ${list.length}</span>
        <div style="display:flex;gap:6px">
          <button class="btn btn-sm" data-p="-1" ${page === 0 ? "disabled" : ""}>← Назад</button>
          <span class="chip">${page + 1} / ${pages}</span>
          <button class="btn btn-sm" data-p="1" ${page >= pages - 1 ? "disabled" : ""}>Дальше →</button>
        </div>
      </div>`;

    t.querySelectorAll("th.sortable").forEach((th) => th.addEventListener("click", () => {
      const k = th.dataset.k;
      sort = sort.key === k ? { key: k, dir: -sort.dir } : { key: k, dir: k === "map" ? 1 : -1 };
      draw();
    }));
    t.querySelectorAll("tr.click").forEach((tr) => tr.addEventListener("click", (e) => {
      if (e.target.closest("[data-ext]")) return;
      location.href = tr.dataset.href;
    }));
    t.querySelectorAll("[data-p]").forEach((b) => b.addEventListener("click", () => {
      page += Number(b.dataset.p);
      draw();
      window.scrollTo({ top: t.offsetTop - 90, behavior: "smooth" });
    }));
  }

  boot();
})();
