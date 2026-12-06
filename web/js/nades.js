/* Гайд по раскидкам: карты пула со ссылками на cs2nades.gg, свои карты игрока первыми. */
(function () {
  const { esc, pct, mapName, api, icons: I } = App;
  App.renderHeader("nades");
  App.initAssistant();

  const root = document.getElementById("app");
  const nick = App.lastNick();

  const STEPS = [
    ["Выбери 2–3 карты", "Начни с трёх карт, которые играешь чаще всего: они отмечены оранжевым."],
    ["По 3 гранаты на позицию", "На каждой карте выучи смок, флешку и молотов для своей обычной позиции за T и за CT."],
    ["Отработай на пустом сервере", "Каждую раскидку повтори 10 раз подряд, пока она не будет получаться без подсказки."],
    ["Используй в матчах", "Следующие 10 матчей бросай выученные гранаты в каждом раунде, где есть деньги на полный набор."],
    ["Проверь результат", "Через 10 матчей открой «Сравнение → Два периода» и посмотри на урон гранатами и успешность флешек."],
  ];

  async function boot() {
    root.innerHTML = App.loading("Загружаем…");
    let catalog, maps = [];
    try {
      catalog = await api("/api/training/catalog");
      if (nick) maps = await api(`/api/players/${encodeURIComponent(nick)}/maps`).catch(() => []);
    } catch (e) {
      root.innerHTML = App.errorState(e, boot);
      return;
    }
    const nades = catalog.nades || { maps: [] };
    const mine = Object.fromEntries(maps.map((m) => [m.map, m]));
    const ordered = [...nades.maps].sort((a, b) => ((mine[b] || {}).matches || 0) - ((mine[a] || {}).matches || 0));

    root.innerHTML = `
      <div class="page-title"><div>
        <div class="eyebrow">Тренировка</div>
        <h1>Гайд по раскидкам гранат</h1>
        <p class="sub" style="margin:8px 0 0">Смоки, молотовы и флешки по картам. Раскидки открываются на
          <a href="${esc(nades.source)}" target="_blank" rel="noopener" style="color:var(--orange)">cs2nades.gg</a>.
          ${nick ? `Карты игрока <b>${esc(nick)}</b> идут первыми.` : ""}</p>
      </div></div>

      <div class="nade-grid">
        ${ordered.map((m, i) => {
          const s = mine[m];
          const top = s && i < 3;
          const url = nades.url.replace("{map}", m.replace(/^de_/, ""));
          return `<a class="train-card nade-map${top ? " mine" : ""}" href="${esc(url)}" target="_blank" rel="noopener">
            <div class="train-cover c-utility${nades.image ? " has-img" : ""}">${nades.image
              ? `<img src="${esc(nades.image.replace("{map}", m))}" alt="" loading="lazy">`
              : `<span class="ic">${App.trainIcons.utility}</span>`}
              <span class="kind">${top ? "Твоя карта" : "Карта пула"}</span>
              <span class="name">${esc(mapName(m))}</span></div>
            <div class="train-body">
              <p>${s ? `Матчей: ${s.matches} · победы ${pct(s.win_rate, 0)}` : "Нет матчей в выбранной статистике"}</p>
              <span class="go">Открыть раскидки ${I.open}</span>
            </div></a>`;
        }).join("")}
      </div>

      <section class="section card">
        <div class="card-head"><h2>Как учить раскидки</h2></div>
        <ol class="stack" style="margin:0;padding-left:20px">
          ${STEPS.map(([t, d]) => `<li><b>${t}.</b> <span class="sub">${d}</span></li>`).join("")}
        </ol>
      </section>`;
  }

  boot();
})();
