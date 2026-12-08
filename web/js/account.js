(function () {
  const { esc, fmt, fmtDate, levelBadge, initials, api, toast, icons: I } = App;
  App.renderHeader("account");
  App.initAssistant();

  const root = document.getElementById("app");
  const flash = sessionStorage.getItem("fa_flash");
  if (flash) { sessionStorage.removeItem("fa_flash"); toast(flash); }

  function playerCard(p) {
    const href = `/player/${encodeURIComponent(p.nickname)}`;
    return `<div class="saved-player">
      <a class="player-row" href="${href}">
        <div class="avatar" style="width:44px;height:44px;font-size:16px;border-radius:12px">${initials(p.nickname)}</div>
        <div class="nick">${esc(p.nickname)}<div class="muted" style="font-size:12px;font-weight:500">${p.current_elo ? "" : "ещё не загружен"}</div></div>
        ${p.current_elo ? `<span class="elo">${fmt(p.current_elo, 0)}</span>` : ""}
        ${levelBadge(p.skill_level)}
      </a>
      <button class="icon-btn" data-unsave="${esc(p.nickname)}" title="Убрать из сохранённых">${I.trash}</button>
    </div>`;
  }

  function render(data) {
    const u = data.user;
    const ai = data.ai || {};
    root.innerHTML = `
      <div class="page-title">
        <div><div class="eyebrow">Личный кабинет</div><h1>${esc(u.username)}</h1>
          <p class="sub" style="margin:8px 0 0">Аккаунт с ${esc(fmtDate(u.created_at))}</p></div>
        <button class="btn" data-logout>Выйти</button>
      </div>

      <div class="grid grid-3">
        <div class="card stat-tile"><div class="muted">ИИ-разборов сохранено</div><div class="big">${fmt(data.reports, 0)}</div>
          <a class="btn btn-sm" href="/ai">${I.spark} Мои разборы</a></div>
        <div class="card stat-tile"><div class="muted">Вопросов к ИИ сегодня</div>
          <div class="big">${fmt(ai.used_today, 0)}<small> / ${fmt(ai.daily_limit, 0)}</small></div>
          <div class="usage-bar"><i style="width:${Math.min(100, ((ai.used_today || 0) / (ai.daily_limit || 1)) * 100)}%"></i></div></div>
        <div class="card stat-tile"><div class="muted">Сохранённых игроков</div><div class="big">${fmt(data.saved_players.length, 0)}</div>
          <span class="muted" style="font-size:13px">Звёздочка ☆ на странице игрока</span></div>
      </div>

      <section class="section card">
        <div class="card-head"><h2>Мой ник на FACEIT</h2></div>
        <form class="inline-form" data-profile autocomplete="off">
          <input class="input" name="nick" maxlength="40" placeholder="Ваш ник на FACEIT" value="${esc(u.faceit_nickname || "")}">
          <button class="btn btn-primary">Сохранить</button>
          ${u.faceit_nickname ? `<a class="btn" href="/player/${encodeURIComponent(u.faceit_nickname)}">${I.chart} Мой дашборд</a>` : ""}
        </form>
        <p class="muted hint">Ник подставляется в ИИ-тренер и открывается одной кнопкой.</p>
      </section>

      <section class="section">
        <h2>Сохранённые игроки</h2>
        <div class="saved-grid">${data.saved_players.length ? data.saved_players.map(playerCard).join("")
          : `<div class="state" style="padding:30px;grid-column:1/-1"><h3>Пока никого</h3><p>Откройте игрока и нажмите «Сохранить», чтобы он появился здесь.</p></div>`}</div>
      </section>

      <section class="section grid grid-2">
        <div class="card">
          <div class="card-head"><h2>Смена пароля</h2></div>
          <form class="stack-form" data-password autocomplete="on">
            <input type="text" name="username" autocomplete="username" value="${esc(u.username)}" hidden>
            <input class="input" type="password" name="current" placeholder="Текущий пароль" autocomplete="current-password" required>
            <input class="input" type="password" name="next" placeholder="Новый пароль (от 8 символов)" autocomplete="new-password" required minlength="8">
            <button class="btn btn-primary">Сменить пароль</button>
          </form>
          <p class="muted hint">После смены пароля другие устройства выйдут из аккаунта.</p>
        </div>
        <div class="card">
          <div class="card-head"><h2>Безопасность</h2></div>
          <p class="sub" style="margin-top:0">Активных входов: <b>${fmt(data.sessions, 0)}</b></p>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn" data-logout-all>Выйти на других устройствах</button>
            <button class="btn btn-danger" data-delete>Удалить аккаунт</button>
          </div>
          <form class="stack-form" data-delete-form hidden style="margin-top:14px">
            <p class="sub" style="margin:0">Аккаунт, разборы и сохранённые игроки удалятся навсегда. Статистика игроков на сайте останется.</p>
            <input class="input" type="password" name="password" placeholder="Пароль для подтверждения" autocomplete="current-password" required>
            <button class="btn btn-danger">Удалить навсегда</button>
          </form>
        </div>
      </section>`;

    root.querySelector("[data-logout]").addEventListener("click", App.logout);

    root.querySelector("[data-profile]").addEventListener("submit", async (e) => {
      e.preventDefault();
      const nick = e.target.nick.value.trim();
      try {
        await api("/api/me", { method: "PATCH", body: { faceit_nickname: nick || null } });
        if (nick) App.setLastNick(nick);
        toast("Сохранено");
        load();
      } catch (err) { toast(App.friendlyError(err), true); }
    });

    root.querySelector(".saved-grid").addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-unsave]");
      if (!btn) return;
      try {
        await App.savedPlayers.remove(btn.dataset.unsave);
        btn.closest(".saved-player").remove();
      } catch (err) { toast(App.friendlyError(err), true); }
    });

    root.querySelector("[data-password]").addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = e.target;
      try {
        await api("/api/auth/password", { method: "POST", body: { current_password: f.current.value, new_password: f.next.value } });
        f.reset();
        toast("Пароль изменён");
        load();
      } catch (err) { toast(App.friendlyError(err), true); }
    });

    root.querySelector("[data-logout-all]").addEventListener("click", async () => {
      try {
        await api("/api/auth/logout-all", { method: "POST" });
        toast("Другие устройства вышли из аккаунта");
        load();
      } catch (err) { toast(App.friendlyError(err), true); }
    });

    const delForm = root.querySelector("[data-delete-form]");
    root.querySelector("[data-delete]").addEventListener("click", () => { delForm.hidden = !delForm.hidden; });
    delForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!confirm("Точно удалить аккаунт? Это нельзя отменить.")) return;
      try {
        await api("/api/me/delete", { method: "POST", body: { password: e.target.password.value } });
        sessionStorage.removeItem("fa_ai_chat");
        location.href = "/";
      } catch (err) { toast(App.friendlyError(err), true); }
    });
  }

  async function load() {
    try {
      render(await api("/api/me"));
    } catch (err) {
      if (err.code === "auth_required") { location.replace(App.loginUrl()); return; }
      root.innerHTML = `<div class="state"><h3>Не удалось загрузить</h3><p>${esc(App.friendlyError(err))}</p>
        <button class="btn btn-primary" data-reload>Повторить</button></div>`;
      root.querySelector("[data-reload]").addEventListener("click", () => location.reload());
    }
  }

  root.innerHTML = `<div class="skeleton" style="height:90px;margin-top:20px"></div>
    <div class="grid grid-3 section">${'<div class="skeleton" style="height:130px"></div>'.repeat(3)}</div>`;
  App.authReady.then((user) => {
    if (!user) { location.replace(App.loginUrl()); return; }
    load();
  });
})();
