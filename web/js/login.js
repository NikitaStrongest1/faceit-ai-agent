(function () {
  const { esc, api, icons: I } = App;
  App.renderHeader("login");

  const root = document.getElementById("app");
  const sp = new URLSearchParams(location.search);
  // возвращаемся только на страницы своего сайта
  const rawNext = sp.get("next") || "/";
  const next = /^\/(?![\/\\])/.test(rawNext) && !rawNext.startsWith("/login") ? rawNext : "/";
  let mode = sp.get("mode") === "register" ? "register" : "login";

  function render() {
    const reg = mode === "register";
    root.innerHTML = `
      <div class="auth-wrap">
        <div class="card auth-card">
          <div class="tabs auth-tabs" role="tablist">
            <button type="button" data-mode="login" class="${reg ? "" : "on"}">Вход</button>
            <button type="button" data-mode="register" class="${reg ? "on" : ""}">Регистрация</button>
          </div>
          <h1>${reg ? "Создать аккаунт" : "С возвращением"}</h1>
          <p class="sub">${reg
            ? "Статистика FACEIT, сравнение игроков и ИИ-тренер доступны после регистрации. Разборы и сохранённые игроки будут только вашими."
            : "Войдите, чтобы открыть статистику, свои ИИ-разборы и сохранённых игроков."}</p>
          <form class="auth-form" autocomplete="on" novalidate>
            <div class="field"><label for="username">Логин</label>
              <input class="input" id="username" name="username" autocomplete="username" required
                minlength="3" maxlength="32" pattern="[A-Za-z0-9_.\\-]+" placeholder="Например: shyngys_cs" autofocus></div>
            <div class="field"><label for="password">Пароль</label>
              <div class="pw-wrap">
                <input class="input" id="password" name="password" type="password" required minlength="8" maxlength="128"
                  autocomplete="${reg ? "new-password" : "current-password"}" placeholder="${reg ? "Не короче 8 символов" : "Ваш пароль"}">
                <button type="button" class="pw-toggle" data-toggle title="Показать пароль">👁</button>
              </div></div>
            ${reg ? `<div class="field"><label for="password2">Пароль ещё раз</label>
              <input class="input" id="password2" name="password2" type="password" required autocomplete="new-password"></div>
              <p class="muted hint">Логин: латинские буквы, цифры, точка, _ или -. Пароль храним только в виде хэша.</p>` : ""}
            <div class="form-error" role="alert" hidden></div>
            <button class="btn btn-primary btn-block" type="submit">${I.user} ${reg ? "Зарегистрироваться" : "Войти"}</button>
          </form>
        </div>
      </div>`;

    root.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => {
      mode = b.dataset.mode;
      render();
    }));
    const pw = root.querySelector("#password");
    root.querySelector("[data-toggle]").addEventListener("click", () => {
      pw.type = pw.type === "password" ? "text" : "password";
    });

    const form = root.querySelector("form");
    const errBox = root.querySelector(".form-error");
    const showErr = (msg) => { errBox.textContent = msg; errBox.hidden = false; };

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      errBox.hidden = true;
      const username = form.username.value.trim();
      const password = form.password.value;
      if (!/^[A-Za-z0-9_.-]{3,32}$/.test(username)) return showErr("Логин: от 3 до 32 символов, латинские буквы, цифры, точка, _ или -");
      if (password.length < 8) return showErr("Пароль должен быть не короче 8 символов");
      if (reg && password !== form.password2.value) return showErr("Пароли не совпадают");

      const btn = form.querySelector("button[type=submit]");
      btn.disabled = true;
      try {
        await api(`/api/auth/${reg ? "register" : "login"}`, { method: "POST", body: { username, password } });
        // старые разборы из этого браузера переносим в аккаунт
        try {
          const n = await App.reports.importLegacy();
          if (n) sessionStorage.setItem("fa_flash", `Старые разборы из браузера перенесены в аккаунт: ${n}`);
        } catch (err) { /* не мешаем входу */ }
        sessionStorage.removeItem("fa_ai_chat");
        location.href = next;
      } catch (err) {
        showErr(err.code === "username_taken" ? "Такой логин уже занят, выберите другой" : App.friendlyError(err));
        btn.disabled = false;
      }
    });
  }

  App.authReady.then((user) => {
    if (user) { location.replace(next); return; }
    render();
  });
})();
