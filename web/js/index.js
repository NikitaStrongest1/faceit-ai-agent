(function () {
  const { esc, fmt, levelBadge, initials, timeAgo, icons: I } = App;
  App.renderHeader("home");
  App.initAssistant();

  const TEAM = [
    { login: "NikitaStrongest1", role: "Автор проекта" },
    { login: "DevShyngys", role: "Соавтор" },
  ];
  const GH = '<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></svg>';

  const root = document.getElementById("app");
  const last = App.lastNick();

  root.innerHTML = `
    <section class="home-hero">
      <div class="eyebrow">CS2 · FACEIT Data API</div>
      <h1>Статистика, которая показывает,<br><em>как поднять ELO</em></h1>
      <p>Дашборды по матчам, картам и периодам, сравнение с другом и разбор от ИИ-тренера: что у тебя получается и над чем работать.</p>
      <form class="big-search" autocomplete="off">
        <input name="q" placeholder="Введите ник на FACEIT" value="${esc(last)}" autofocus>
        <button class="btn btn-primary">${I.search} Найти</button>
      </form>
    </section>

    <section class="section" id="my-players" hidden>
      <div class="card-head"><h2>Мои игроки</h2><a class="muted" style="font-size:13px" href="/account">Личный кабинет →</a></div>
      <div class="grid grid-3"></div>
    </section>

    <section class="section">
      <h2>Игроки в базе</h2>
      <div id="players" class="grid grid-3">
        ${'<div class="skeleton" style="height:64px"></div>'.repeat(3)}
      </div>
    </section>

    <section class="section">
      <h2>Что умеет сайт</h2>
      <div class="grid grid-3">
        ${feature(I.chart, "Дашборд игрока", "K/D, ADR, HS%, win rate, форма по матчам и карты. Фильтры по числу матчей, периоду и карте.", "")}
        ${feature(I.list, "История матчей", "Каждый матч со счётом, K-D-A, ADR, entry и клатчами. Сортировка и фильтр по результату.", "/matches")}
        ${feature(I.target, "Сильные и слабые стороны", "Сравнение с нормой твоего уровня, роль в команде и какие карты брать или банить.", "/insights")}
        ${feature(I.vs, "Сравнение", "Два игрока на одном дашборде или один игрок в двух периодах.", "compare")}
        ${feature(I.spark, "ИИ-инсайты", "Задай вопрос ассистенту и открой разбор с рекомендациями на отдельной странице.", "ai")}
        ${feature(I.refresh, "Свежие данные", "Матчи подтягиваются с FACEIT автоматически. Кнопка «Обновить» загрузит новые игры.", "")}
      </div>
    </section>
    <section class="section">
      <div class="card-head"><h2>Команда проекта</h2></div>
      <p class="muted" style="margin:-4px 0 14px">Сайт сделан командой из двух человек. Код и другие наши проекты на GitHub.</p>
      <div class="team-grid">
        ${TEAM.map((m) => `
          <a class="team-card" href="https://github.com/${m.login}" target="_blank" rel="noopener">
            <img src="https://github.com/${m.login}.png?size=112" alt="${m.login}" loading="lazy" data-fallback="${m.login.slice(0, 2)}">
            <div class="who">
              <div class="gh-name">${m.login}</div>
              <div class="gh-role">${m.role}</div>
            </div>
            <span class="gh-link">${GH}GitHub</span>
          </a>`).join("")}
      </div>
    </section>

    <footer class="foot">Данные: FACEIT Data API. Сайт не связан с FACEIT.</footer>
  `;

  root.querySelectorAll("img[data-fallback]").forEach((img) =>
    img.addEventListener("error", () =>
      img.replaceWith(Object.assign(document.createElement("div"), { className: "avatar", textContent: img.dataset.fallback }))));

  function feature(icon, title, text, sub) {
    let href = "#";
    if (sub === "compare") href = "/compare" + (last ? "?a=" + encodeURIComponent(last) : "");
    else if (sub === "ai") href = "/ai";
    else if (last) href = `/player/${encodeURIComponent(last)}${sub}`;
    return `<a class="feature" href="${href}" data-needs-nick="${href === "#" ? 1 : ""}">
      <div class="ic">${icon}</div><h3>${title}</h3><p>${text}</p></a>`;
  }

  root.querySelectorAll("[data-needs-nick='1']").forEach((a) =>
    a.addEventListener("click", (e) => {
      e.preventDefault();
      const inp = root.querySelector(".big-search input");
      inp.focus();
      App.toast("Сначала введите ник игрока");
    }));

  root.querySelector(".big-search").addEventListener("submit", (e) => {
    e.preventDefault();
    App.goPlayer(e.target.q.value);
  });

  const playerRow = (p, sub) => `
      <a class="player-row" href="/player/${encodeURIComponent(p.nickname)}">
        <div class="avatar" style="width:44px;height:44px;font-size:16px;border-radius:12px">${initials(p.nickname)}</div>
        <div class="nick">${esc(p.nickname)}<div class="muted" style="font-size:12px;font-weight:500">${sub}</div></div>
        ${p.current_elo ? `<span class="elo">${fmt(p.current_elo, 0)}</span>` : ""}
        ${levelBadge(p.skill_level)}
      </a>`;

  // сохранённые игроки вошедшего пользователя
  App.authReady.then(async (user) => {
    if (!user) return;
    const mine = await App.savedPlayers.list().catch(() => []);
    if (!mine.length) return;
    const sec = document.getElementById("my-players");
    sec.querySelector(".grid").innerHTML = mine.slice(0, 9)
      .map((p) => playerRow(p, p.current_elo ? "сохранён" : "ещё не загружен")).join("");
    sec.hidden = false;
  });

  App.api("/api/players?limit=12").then((players) => {
    const host = document.getElementById("players");
    if (!players.length) {
      host.outerHTML = `<p class="muted">Пока пусто. Найдите первого игрока через поиск.</p>`;
      return;
    }
    host.innerHTML = players.map((p) => playerRow(p,
      `${fmt(p.matches_in_db, 0)} матчей · обновлён ${esc(timeAgo(p.last_synced_at))}`)).join("");
  }).catch((e) => {
    document.getElementById("players").outerHTML =
      `<div class="notice err">${I.warn}<div><b>База недоступна.</b> ${esc(App.friendlyError(e))}</div></div>`;
  });
})();
