(function () {
  const { esc, fmt, levelBadge, initials, timeAgo, icons: I } = App;
  App.renderHeader("home");
  App.initAssistant();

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
    <footer class="foot">Данные: FACEIT Data API. Сайт не связан с FACEIT.</footer>
  `;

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

  App.api("/api/players?limit=12").then((players) => {
    const host = document.getElementById("players");
    if (!players.length) {
      host.outerHTML = `<p class="muted">Пока пусто. Найдите первого игрока через поиск.</p>`;
      return;
    }
    host.innerHTML = players.map((p) => `
      <a class="player-row" href="/player/${encodeURIComponent(p.nickname)}">
        <div class="avatar" style="width:44px;height:44px;font-size:16px;border-radius:12px">${initials(p.nickname)}</div>
        <div class="nick">${esc(p.nickname)}<div class="muted" style="font-size:12px;font-weight:500">${fmt(p.matches_in_db, 0)} матчей · обновлён ${esc(timeAgo(p.last_synced_at))}</div></div>
        <span class="elo">${fmt(p.current_elo, 0)}</span>
        ${levelBadge(p.skill_level)}
      </a>`).join("");
  }).catch((e) => {
    document.getElementById("players").outerHTML =
      `<div class="notice err">${I.warn}<div><b>База недоступна.</b> ${esc(App.friendlyError(e))}</div></div>`;
  });
})();
