/* Переключение языка RU / EN.
 *
 * Страницы пишутся на русском. В режиме EN каждый новый текст на странице
 * (включая подписи SVG-графиков и подсказки) переводится по словарю ниже:
 * фразы ищутся от самых длинных к коротким. Текст ответа ИИ не трогаем
 * (атрибут data-no-i18n), ИИ сам отвечает на выбранном языке.
 */
(function () {
  "use strict";

  const EN = {
    // шапка и общее
    "Поиск": "Search", "Дашборд": "Dashboard", "Матчи": "Matches", "Карты": "Maps",
    "Сильные стороны": "Strengths", "Сравнение": "Compare", "ИИ-инсайты": "AI insights",
    "Ник на FACEIT": "FACEIT nickname", "Поиск игрока": "Player search",
    "Уровень FACEIT": "FACEIT level", "Страна": "Country",
    "Обновить": "Refresh", "Обновлено": "Updated", "Данные обновлены": "Data updated",
    "Готово, новых матчей": "Done, new matches",
    "Кнопка «Обновить»: загружает новые матчи и перезагружает данные": "Refresh button: loads new matches and reloads data",
    "Загружаем статистику…": "Loading stats…", "Загружаем…": "Loading…",
    "Анализирую матчи…": "Analysing matches…", "Анализирую…": "Analysing…", "Думаю…": "Thinking…",
    "Повторить": "Retry", "К поиску": "Back to search", "Закрыть": "Close",
    "Не получилось": "Something went wrong", "Не удалось загрузить": "Failed to load",
    "Ошибка": "Error", "Неизвестная ошибка": "Unknown error", "Нет данных для графика": "No data for chart",
    "Нет данных": "No data", "Игрок не найден": "Player not found", "Укажите ник игрока": "Enter a player nickname",
    "Такого игрока нет на FACEIT. Проверьте ник: регистр не важен, но буквы и цифры должны совпадать":
      "No such player on FACEIT. Check the nickname: case does not matter, but letters and digits must match",
    "Неверные параметры фильтра": "Invalid filter parameters",
    "Дата начала позже даты конца": "Start date is after end date",
    "Сервер не отвечает. Проверьте, что uvicorn запущен": "Server is not responding. Make sure uvicorn is running",
    "временно ограничил запросы. Подождите минуту и обновите страницу": "is rate limiting requests. Wait a minute and reload the page",
    "Лимит запросов FACEIT, попробуйте через минуту": "FACEIT rate limit, try again in a minute",
    "не найден на FACEIT": "not found on FACEIT", "Матч": "Match", "нет в базе": "is not in the database",
    "Новый игрок загружается с FACEIT при первом открытии: импорт последних 100 матчей занимает до пары минут":
      "A new player is loaded from FACEIT on first open: importing the last 100 matches takes up to a couple of minutes",
    "Первая загрузка игрока: импорт последних 100 матчей занимает до пары минут":
      "First player load: importing the last 100 matches takes up to a couple of minutes",
    "никогда": "never", "только что": "just now", "мин назад": "min ago", "ч назад": "h ago", "дн назад": "d ago",
    "сек": "s", "мин": "min",

    // фильтры
    "Всё время": "All time", "7 дней": "7 days", "30 дней": "30 days", "3 месяца": "3 months",
    "6 месяцев": "6 months", "Год": "Year", "Свой период": "Custom", "Все": "All",
    "Количество матчей": "Number of matches", "Период": "Period", "Карта": "Map", "Все карты": "All maps",
    "Сбросить": "Reset", "ждём выбора дат": "waiting for dates", "все матчи": "all matches",
    "последние": "last", "дней": "days", "месяца": "months", "месяцев": "months",
    "С — по": "From — to", "Применить": "Apply",

    // единицы и формы
    "матчей": "matches", "матча": "matches", "матч": "match", "раундов": "rounds", "раунда": "rounds", "раунд": "round",
    "игроков": "players", "игрока": "players", "побед": "wins", "убийств": "kills",
    "за раунд": "per round", "за матч": "per match", "За раунд": "Per round", "За матч": "Per match",
    "Побед": "Wins", "Поражений": "Losses", "Раундов": "Rounds", "Матчей": "Matches", "Матчей в базе": "Matches in DB",
    "Победы": "Wins", "Поражения": "Losses", "Победа": "Win", "Поражение": "Loss",
    "выше нормы": "above norm", "ниже нормы": "below norm", "в норме": "normal", "норма уровня": "level norm",
    "Норма уровня": "Level norm", "выше": "above", "ниже": "below", "среднее": "average", "лучше": "better",
    "из": "of", "по": "to", "с": "from", "С": "From", "и": "and", "или": "or", "в": "in", "на": "on", "у": "at",

    // метрики
    "Убийств за матч": "Kills per match", "Смертей за раунд": "Deaths per round", "Ассистов за раунд": "Assists per round",
    "убийств за раунд": "kills per round", "Успешность entry": "Entry success", "Частота entry": "Entry rate",
    "Первых убийств за раунд": "First kills per round", "Гранат за матч": "Utility per match",
    "Урон гранатами за матч": "Utility damage per match", "Успешность гранат": "Utility success",
    "Флешек за матч": "Flashes per match", "Успешность флешек": "Flash success",
    "Ослеплено за матч": "Enemies flashed per match", "Доля AWP-убийств": "AWP kill share",
    "Мультикиллы за раунд": "Multikills per round", "Мультикиллы": "Multikills",
    "Клатчи 1v1 / 1v2": "Clutches 1v1 / 1v2", "Клатчи 1v1": "Clutches 1v1", "Клатчи 1v2": "Clutches 1v2", "Клатчи": "Clutches",
    "Хедшоты": "Headshots", "Первые убийства / раунд": "First kills / round", "Первые убийства": "First kills",
    "Ослеплено / матч": "Flashed / match", "Ослеплено": "Flashed", "Флешек / матч": "Flashes / match",
    "Флешки / ослеплено": "Flashes / flashed", "Флешки": "Flashes", "Гранаты": "Utility",
    "Успешные гранаты": "Successful utility", "Успешные флешки": "Successful flashes",
    "Урон гранатами": "Utility damage", "Урон гранат / матч": "Utility dmg / match", "Урон гранат": "Utility dmg",
    "Убийства и смерти": "Kills and deaths", "Убийства: команда игрока": "Kills: player's team",
    "Убийства: соперники": "Kills: opponents", "Убийства": "Kills", "Смерти": "Deaths",
    "Успешность, %": "Success, %", "Основные показатели": "Key stats", "Показатель": "Stat", "Разница": "Difference",

    // главная
    "Статистика, которая показывает,": "Stats that show you",
    "как поднять ELO": "how to raise your ELO",
    "Дашборды по матчам, картам и периодам, сравнение с другом и разбор от ИИ-тренера: что у тебя получается и над чем работать":
      "Dashboards by matches, maps and periods, comparison with a friend and an AI coach review: what you do well and what to work on",
    "Введите ник на FACEIT": "Enter a FACEIT nickname", "Найти": "Find", "Игроки в базе": "Players in the database",
    "Что умеет сайт": "What the site does", "Дашборд игрока": "Player dashboard",
    "K/D, ADR, HS%, win rate, форма по матчам и карты. Фильтры по числу матчей, периоду и карте":
      "K/D, ADR, HS%, win rate, form by match and maps. Filters by number of matches, period and map",
    "История матчей": "Match history",
    "Каждый матч со счётом, K-D-A, ADR, entry и клатчами. Сортировка и фильтр по результату":
      "Every match with score, K-D-A, ADR, entries and clutches. Sorting and filter by result",
    "Сильные и слабые стороны": "Strengths and weaknesses",
    "Сравнение с нормой твоего уровня, роль в команде и какие карты брать или банить":
      "Comparison with your level's norm, your role in the team and which maps to pick or ban",
    "Два игрока на одном дашборде или один игрок в двух периодах": "Two players on one dashboard or one player across two periods",
    "Задай вопрос ассистенту и открой разбор с рекомендациями на отдельной странице":
      "Ask the assistant and open the review with recommendations on a separate page",
    "Свежие данные": "Fresh data",
    "Матчи подтягиваются с FACEIT автоматически. Кнопка «Обновить» загрузит новые игры":
      "Matches are pulled from FACEIT automatically. The Refresh button loads new games",
    "Данные: FACEIT Data API. Сайт не связан с FACEIT": "Data: FACEIT Data API. This site is not affiliated with FACEIT",
    "Сначала введите ник игрока": "Enter a player nickname first",
    "Пока пусто. Найдите первого игрока через поиск": "Nothing here yet. Find the first player via search",
    "обновлён": "updated", "База недоступна": "Database unavailable",
    "О проекте": "About", "Команда проекта": "Project team",
    "Сайт сделан командой из двух человек. Код и другие наши проекты на GitHub":
      "Built by a team of two. Our code and other projects are on GitHub",
    "Автор проекта": "Project author", "Соавтор": "Co-author", "Профиль на GitHub": "GitHub profile",

    // прогресс: цели, дневник, нормы уровня
    "Прогресс": "Progress", "Цели и тренировки": "Goals and training", "Цели": "Goals", "Дневник": "Journal",
    "Мой уровень": "My level", "Видно только вам": "Visible only to you", "Считается по матчам": "Based on matches of",
    "Укажите свой ник FACEIT, чтобы считать цели и нормы": "Set your FACEIT nickname to track goals and norms",
    "Цели и нормы уровня считаются по матчам этого ника. Дневник можно вести и без него":
      "Goals and level norms use this nickname's matches. The journal works without it",
    "Цели по показателям": "Stat goals", "архив": "archive", "в архиве": "archived", "Новая цель": "New goal",
    "целей": "goals", "Поставить цель": "Set goal", "Цель поставлена": "Goal set",
    "Срок (необязательно)": "Deadline (optional)", "Цель": "Goal", "цель": "goal",
    "✓ цель достигнута": "✓ goal reached", "сейчас, последние": "now, last", "старт": "start", "пройдено": "done",
    "Изменить": "Edit", "В архив": "Archive", "Вернуть": "Restore", "Удалить цель": "Delete goal", "Удалить цель?": "Delete goal?",
    "Нет матчей за 12 недель": "No matches in 12 weeks", "Неделя с": "Week of",
    "Нужен ник FACEIT": "FACEIT nickname needed", "Укажите его выше, чтобы ставить цели": "Set it above to add goals",
    "Сейчас": "Now", "Пока нет данных по этому показателю": "No data for this stat yet", 
    "Дневник тренировок": "Training journal", "Добавить тренировку": "Add training", "Что тренировал": "What you trained",
    "Минут": "Minutes", "Заметка (необязательно)": "Note (optional)", "Записать": "Save", "Тренировка записана": "Training saved",
    "Записей пока нет": "No entries yet", "Удалить запись": "Delete entry", "Минут тренировок": "Training minutes",
    "Помогло ли?": "Did it help?", "матчи до и после": "matches before and after", "Все тренировки": "All training",
    "▲ помогло": "▲ helped", "▼ стало хуже": "▼ got worse", "без изменений": "no change",
    "мало матчей после": "too few matches after", "нет матчей до": "no matches before",
    "матчей до": "matches before", "после:": "after:", "трен.": "sessions", 
    "Укажите ник FACEIT, и сайт сравнит матчи до и после тренировок": "Set your FACEIT nickname and the site will compare matches before and after training",
    "Добавьте первую тренировку: сайт сравнит показатели матчей до и после неё": "Add your first training: the site will compare match stats before and after it",
    "Сравнение с игроками своего уровня ELO": "Compared with players of your ELO level", "Обновить нормы": "Refresh norms",
    "Загружаем игроков из ваших матчей…": "Loading players from your matches…",
    "Твой уровень": "Your level", "Матчей игроков уровня": "Level players' matches", "игроков, за полгода": "players, last 6 months",
    "Выше / ниже нормы": "Above / below norm", "показателям": "stats",
    "Ты против своего уровня": "You vs your level", "серая зона — половина матчей уровня": "grey zone — middle half of level matches",
    "для твоего уровня норма": "for your level the norm is", "у тебя": "you have", "ты выше": "you are above",
    "ты ниже": "you are below", "ты на уровне": "you are on par", "на уровне": "on par",
    "мало матчей уровня с этим показателем": "too few level matches with this stat",
    "Мало данных для уровня": "Not enough data for level", "Ещё не разобрано ваших матчей за полгода": "Your matches from the last 6 months not analysed yet",
    "«Обновить нормы» берёт до 15 за раз": "“Refresh norms” takes up to 15 at a time",
    "Добавлено игроков-матчей": "Player-matches added",

    // дашборд
    "Профиль игрока": "Player profile", "Все матчи": "All matches", "Последние 10": "Last 10",
    "Форма: K/D по матчам": "Form: K/D by match", "Среднее за 5 матчей": "5-match average", "Среднее за 5": "5-match avg",
    "Победы и поражения": "Wins and losses", "Лучшая серия": "Best streak", "Серия": "Streak",
    "Чем убивает": "Kills by weapon", "Пистолеты": "Pistols", "Винтовки и др": "Rifles etc", "Нож и Zeus": "Knife and Zeus",
    "клатчи и гранаты": "clutches and utility", "по матчам": "by match", "по картам": "by map",
    "пунктир — норма уровня": "dashed — level norm", "цвет — сравнение с нормой уровня": "colour — compared with level norm",
    "Попробуйте другой период или карту": "Try another period or map", "Разбор от ИИ": "AI review",
    "Распределение K/D": "K/D distribution", "Распределение ADR": "ADR distribution",
    "Гистограмма: сколько матчей попало в каждый интервал значения": "Histogram: how many matches fall into each value range",
    "Win rate по картам": "Win rate by map", "Сколько сыграно": "Matches played",
    "Средний ADR по матчам": "ADR by match", "ADR по матчам": "ADR by match",
    "Мультикиллы по типам": "Multikills by type", "Оружие": "Weapons",

    // матчи
    "Загружаем матчи…": "Loading matches…", "Матчей нет": "No matches", "Дата": "Date", "Счёт": "Score",
    "Результат": "Result", "Назад": "Back", "Дальше": "Next", "Показано": "Shown",
    "По выбранным фильтрам ничего не найдено": "Nothing found for the selected filters",
    "Открыть матч на FACEIT": "Open match on FACEIT", "Открыть статистику матча": "Open match stats",
    "ср. ADR": "avg ADR", "ср. HS": "avg HS", "ср. K/D": "avg K/D",

    // карты
    "Считаем статистику по картам…": "Calculating map stats…", "Статистика по картам": "Stats by map",
    "Каждая карта": "Every map", "Среднее по всем картам": "Average across all maps",
    "зелёный — 50% и выше": "green — 50% and above", "лучшая": "best", "худшая": "worst",
    "Матчи на карте": "Matches on map", "Нет матчей по этому фильтру": "No matches for this filter",
    "Выберите другой период": "Choose another period",
    "Карты, где меньше 3 матчей, не участвуют в выборе лучшей и худшей":
      "Maps with fewer than 3 matches are not used to pick the best and worst",

    // матч
    "Загружаем матч…": "Loading match…", "К матчам": "Back to matches", "Комната матча на FACEIT": "Match room on FACEIT",
    "Составы": "Lineups", "Команда игрока": "Player's team", "Соперники": "Opponents", "соперники": "opponents",
    "Соперник": "Opponent", "Тиммейт": "Teammate", "Команда": "Team", "команда": "team",
    "Выберите игрока для анализа": "Choose a player to analyse", "Выбранный игрок": "Selected player", "Выбрать": "Select",
    "Игрок, чей это матч": "The player whose match this is", "все 10 участников матча": "all 10 players of the match",
    "нажмите на строку, чтобы выбрать игрока": "click a row to select a player",
    "Матч против обычной игры": "This match vs usual game", "Этот матч": "This match", "Обычно (50 матчей)": "Usually (50 matches)",
    "обычно» — среднее за последние 50 матчей": "usually» is the average over the last 50 matches", "обычно": "usually",
    "Обычная игра выбранного игрока: последние 50 матчей. Новый игрок импортируется с FACEIT":
      "Selected player's usual game: last 50 matches. A new player is imported from FACEIT",
    "Загружаем историю": "Loading history", "с FACEIT, чтобы сравнить с обычной игрой": "from FACEIT to compare with the usual game",
    "Историю загрузить не удалось": "Failed to load history", "в этом матче": "in this match",
    "Сравнить с": "Compare with", "Разбор ИИ": "AI review", "1-я половина": "1st half", "2-я половина": "2nd half",
    "половина": "half", "ник": "nick", "Овертайм": "Overtime",

    // сильные стороны
    "Ищем сильные и слабые стороны…": "Looking for strengths and weaknesses…", "Источник нормы": "Norm source",
    "Нужно больше матчей по выбранному фильтру": "More matches are needed for the selected filter",
    "Показатели против нормы уровня": "Stats vs level norm", "Получить план от ИИ": "Get a plan from AI",
    "Роль и карты": "Role and maps", "Сравнить с другим игроком": "Compare with another player",
    "Универсальный игрок": "All-round player",
    "Явно сильных сторон выше нормы уровня не нашлось. Смотрите показатели ниже":
      "No clear strengths above the level norm. See the stats below",
    "Явной роли по статистике не видно: доля AWP-убийств и entry в пределах нормы":
      "No clear role in the stats: AWP kill share and entries are within the norm",
    "большой разрыв": "big gap", "игроки того же уровня в базе": "players of the same level in the database",
    "норма (25–75%)": "norm (25–75%)", "относительно": "relative",
    "фиксированные пороги для уровней 8–10": "fixed thresholds for levels 8–10", "Зоны роста": "Areas to improve",
    "Брать": "Pick", "Банить": "Ban", "брать": "pick", "банить": "ban",

    // правила (services/insights.py)
    "Сильный entry-игрок": "Strong entry player",
    "Часто открываешь раунд и выигрываешь первые дуэли. Держи эту роль, договаривайся с командой о трейдах за тобой":
      "You often open rounds and win the first duels. Keep this role and agree with your team on trades behind you",
    "Слишком рискованные выходы": "Too risky entries",
    "Много пытаешься открыть раунд, но проигрываешь первую дуэль. Выходи после флешки тиммейта или в паре, чаще играй от трейда":
      "You often try to open the round but lose the first duel. Go in after a teammate's flash or in a pair, play for trades more",
    "Много урона без добиваний": "Lots of damage without kills",
    "ADR высокий, а убийств за раунд мало: противников часто не добиваешь. Подтяни стрельбу и контроль отдачи, доигрывай раненых":
      "High ADR but few kills per round: you often leave enemies alive. Work on shooting and recoil control, finish off the wounded",
    "Низкий процент попаданий в голову": "Low headshot percentage",
    "Работай над прицелом на уровне головы: тренировка префайров и кроссхейр-плейсмента на aim-картах":
      "Work on head-level aim: practise prefires and crosshair placement on aim maps",
    "Точный прицел": "Accurate aim",
    "Высокий процент хедшотов: прицел на уровне головы поставлен хорошо": "High headshot percentage: your crosshair sits at head level",
    "Мало используешь гранаты": "Not enough utility",
    "Мало гранат за матч и мало урона ими. Выучи 2–3 раскидки на каждую свою позицию и покупай полный набор, когда есть деньги":
      "Few grenades per match and little damage with them. Learn 2–3 lineups for each of your positions and buy a full set when you have money",
    "Сильные гранаты": "Strong utility",
    "Наносишь много урона гранатами, хорошо используешь молотовы и HE": "You deal a lot of utility damage and use molotovs and HE well",
    "Хорошая поддержка": "Good support",
    "Много флешек и много ослеплённых врагов: ты хорошо помогаешь команде заходить":
      "Many flashes and many blinded enemies: you help your team take sites",
    "Флешки слепят своих или неэффективны": "Flashes blind teammates or are ineffective",
    "Флешек бросаешь достаточно, но успешных мало. Проверь лайнапы, кидай поп-флешки и предупреждай команду":
      "You throw enough flashes but few are successful. Check lineups, throw pop flashes and warn your team",
    "Сильный клатчер": "Strong clutcher",
    "Хорошо выигрываешь раунды в меньшинстве. Не спеши в клатчах, это работает":
      "You win rounds while outnumbered. Take your time in clutches, it works",
    "Проигрываешь клатчи": "Losing clutches",
    "В клатчах результат ниже нормы. Используй время, звук и изоляцию дуэлей, не выходи на двоих сразу":
      "Clutch results are below the norm. Use time, sound and isolated duels, do not fight two at once",
    "Выигрываешь дуэли": "Winning duels", "K/D выше нормы для твоего уровня": "K/D is above the norm for your level",
    "Часто умираешь": "Dying too often",
    "K/D ниже нормы. Меньше пиков без информации, играй от позиции и трейдов":
      "K/D is below the norm. Fewer peeks without info, play positions and trades",
    "Высокий урон": "High damage",
    "Средний урон за раунд выше нормы, ты стабильно влияешь на раунды": "Average damage per round is above the norm, you consistently impact rounds",
    "Много мультикиллов": "Many multikills", "Часто берёшь несколько убийств за раунд": "You often get several kills in a round",
    "Основная роль AWP": "Main AWPer",
    "Большая доля убийств со снайперки: ты основной AWP команды": "Large share of sniper kills: you are the team's main AWPer",
    "Нужно хотя бы 2 карты по": "Need at least 2 maps with", "Нужно хотя бы": "Need at least",
    "матчей по выбранному фильтру": "matches for the selected filter",
    "Сильные и слабые карты: лучше всего": "Strong and weak maps: best is", "хуже всего": "worst is",
    "Бери": "Pick", "баннь": "ban",
    "Результат по картам ровный, большого разрыва нет": "Results across maps are even, no big gap",
    "Относительно слабее": "Relatively weaker",
    "Явных проблем нет, но этот показатель у тебя ниже остальных относительно нормы уровня. С него проще всего начать рост":
      "No obvious problems, but this stat is lower than the rest relative to your level norm. It is the easiest place to start improving",
    "убийств за раунд (K/R)": "kills per round (K/R)", "частота entry": "entry rate", "успешность entry": "entry success",
    "первых убийств за раунд": "first kills per round", "клатчи 1v1": "clutches 1v1", "клатчи 1v2": "clutches 1v2",
    "гранат за матч": "utility per match", "урон гранатами за матч": "utility damage per match",
    "успешность гранат": "utility success", "флешек за матч": "flashes per match", "успешность флешек": "flash success",
    "ослеплённых врагов за матч": "enemies flashed per match", "доля убийств со снайперки": "sniper kill share",
    "мультикиллы за раунд": "multikills per round",

    // сравнение
    "Два игрока": "Two players", "Два периода": "Two periods", "Игрок против игрока": "Player vs player",
    "Игрок в двух периодах": "Player across two periods", "Игрок A": "Player A", "Игрок B": "Player B",
    "Ник первого игрока": "First player's nickname", "Ник второго игрока": "Second player's nickname", "Ник игрока": "Player nickname",
    "Введите два ника": "Enter two nicknames", "Введите ник": "Enter a nickname", "Выберите двух разных игроков": "Choose two different players",
    "Сравнить": "Compare", "Поменять местами": "Swap",
    "Оба игрока получат одинаковые фильтры: число матчей, период и карту":
      "Both players get the same filters: number of matches, period and map",
    "Сравним, как игрок играл в двух разных периодах": "Let's compare how a player played in two different periods",
    "Период A (новый)": "Period A (new)", "Период B (старый)": "Period B (old)", "Период A": "Period A", "Период B": "Period B",
    "дней против прошлых 30": "days vs previous 30", "дней против прошлых 7": "days vs previous 7",
    "месяца против прошлых 3": "months vs previous 3", "против прошлых": "vs previous", "Полгода против прошлых полугода": "Half a year vs previous half",
    "Сравниваем игроков…": "Comparing players…", "Сравниваем периоды…": "Comparing periods…",
    "Начало периода позже конца": "Period start is after its end", "Не хватает матчей": "Not enough matches",
    "Нет матчей в одном из периодов": "No matches in one of the periods", "нет матчей по выбранным фильтрам": "no matches for the selected filters",
    "Выберите другие даты. Матчи в базе: с": "Choose other dates. Matches in the database: from",
    "В цифрах": "In numbers", "Все показатели в цифрах": "All stats in numbers",
    "Ключевые показатели цифрами: лучшее значение в зелёной плашке, худшее в красной":
      "Key stats as numbers: the better value is in green, the worse in red",
    "зелёный — лучше": "green — better", "Форма: K/D, среднее за 5 матчей": "Form: K/D, 5-match average",
    "на общих картах": "on common maps", "Последний матч": "Last match", "последний матч": "last match",
    "матчей назад": "matches ago", "матчей, период B": "matches, period B",
    "В новом периоде результаты хуже: лучше только": "Results are worse in the new period: better only in",
    "прогрессирует: в новом периоде лучше по": "is improving: better in the new period in",
    "Игра на том же уровне": "Playing at the same level", "показателей из": "stats out of", "показателям из": "stats out of",
    "п.п": "pp", "За раунд, сравнение": "Per round, comparison",

    // ИИ
    "ИИ-ассистент": "AI assistant", "Тренер по CS2 на основе вашей статистики": "CS2 coach based on your stats",
    "Привет! Я разберу статистику игрока и подскажу, над чем работать": "Hi! I'll review the player's stats and suggest what to work on",
    "Учитываю текущие фильтры страницы: число матчей, период и карту. Задайте вопрос или нажмите «Полный разбор»":
      "I use the page's current filters: number of matches, period and map. Ask a question or press «Full review»",
    "Спросите про свою игру…": "Ask about your game…", "Отправить": "Send", "Очистить чат": "Clear chat",
    "Полный разбор моей игры": "Full review of my game", "Как поднять K/D": "How to raise K/D", "Как поднять K/D и ADR?": "How do I raise K/D and ADR?",
    "Какие карты мне брать, а какие банить?": "Which maps should I pick and which should I ban?",
    "Составь план тренировок на 10 матчей": "Make a training plan for 10 matches",
    "Открыть инсайты и рекомендации": "Open insights and recommendations", "Открыть инсайты": "Open insights",
    "Отчёт удалён из браузера": "Report removed from the browser",
    "Пока показываю выводы по правилам для": "For now, showing rule-based conclusions for",
    "ИИ сейчас недоступен": "AI is unavailable right now",
    "ключ OpenAI истёк или недействителен. Обновите OPENAI": "the OpenAI key has expired or is invalid. Update OPENAI",
    "ключ OpenAI не задан. Добавьте OPENAI": "the OpenAI key is not set. Add OPENAI",
    "в файле .env и перезапустите сервер": "in the .env file and restart the server", "в файл .env": "to the .env file",
    "закончилась квота или превышен лимит OpenAI. Попробуйте позже": "OpenAI quota exhausted or rate limit exceeded. Try again later",
    "сервис временно недоступен": "the service is temporarily unavailable", "ответил ошибкой": "returned an error",
    "пустой ответ": "empty response",
    "Разборы от ИИ-тренера": "AI coach reviews", "Сохранённые разборы": "Saved reviews", "Все разборы": "All reviews",
    "Разбор игрока": "Player review", "Разбор не найден": "Review not found", "Полный разбор": "Full review",
    "Получить разбор": "Get review", "Спросить снова": "Ask again", "Ответ ИИ-тренера": "AI coach answer",
    "Общая оценка ИИ": "AI overall score", "План на 10 матчей": "10-match plan", "Над чем работать": "What to work on",
    "Рекомендации по правилам, когда ИИ недоступен": "Rule-based recommendations when AI is unavailable",
    "Рекомендации по правилам": "Rule-based recommendations",
    "Ниже рекомендации, собранные по правилам из статистики": "Below are rule-based recommendations built from the stats",
    "Опирается только на цифры из вашей статистики": "Based only on the numbers from your stats",
    "На основе сравнения с нормой уровня": "Based on comparison with the level norm",
    "Все показатели против нормы": "All stats vs norm", "Выше нормы ничего не нашлось": "Nothing above the norm",
    "Мало данных по картам": "Not enough map data", "Мало данных": "Not enough data",
    "Задайте вопрос ассистенту: ответ можно открыть здесь с инсайтами и рекомендациями":
      "Ask the assistant: the answer can be opened here with insights and recommendations",
    "Разборы хранятся в браузере, где их создали": "Reviews are stored in the browser where they were created",
    "Разборы хранятся в этом браузере": "Reviews are stored in this browser",
    "Вопрос (необязательно)": "Question (optional)", "Вопрос": "Question", "Ник": "Nickname", "Игрок": "Player", "Роль": "Role",
    "Например: почему я проигрываю на Ancient?": "For example: why do I lose on Ancient?",
    "Пока пусто": "Nothing yet", "из кэша": "from cache", "по правилам": "rule-based", "главный фокус": "main focus",
    "После 10 матчей открой «Сравнение → Два периода» и проверь, что изменилось":
      "After 10 matches open «Compare → Two periods» and check what changed",
    "ИИ-разбор": "AI review", "ИИ": "AI",
    "Вопрос к ИИ, необязательно": "Question to AI, optional",

    // наглядный разбор ИИ
    "Вердикт ИИ-тренера": "AI coach verdict", "Показатели против нормы": "Stats vs level norm",
    "Карты: процент побед": "Maps: win rate", "План на 10 матчей": "Plan for 10 matches",
    "отмечай, что сделал": "tick off what you did", "← хуже нормы": "← below norm",
    "лучше нормы →": "above norm →", "Мало данных по картам.": "Not enough map data.",
    "Норма уровня:": "Level norm:", "норма": "norm",

    "Разминка перед игрой": "Warm-up before playing", "основа": "base", "совет ИИ": "AI pick",
    "Стрельба с места, прицел на уровне головы, короткие очереди.": "Shoot while stopped, crosshair at head level, short bursts.",
    // тренировки на Cybershoke и раскидки
    "Что тренировать на Cybershoke": "What to train on Cybershoke",
    "Режим Cybershoke": "Cybershoke mode", "Карта мастерской": "Workshop map", "Гайд на сайте": "Site guide",
    "Открыть раскидки": "Open lineups", "Открыть": "Open", "Перейти": "Go",
    "ссылка скоро": "link coming soon", "относительно слабее": "relatively weaker", "норма от": "norm from",
    "Раскидки для твоих карт:": "Lineups for your maps:",
    "Убийств с пистолетов за раунд": "Pistol kills per round",
    "Раскидки гранат · FaceitStats": "Grenade lineups · FaceitStats",
    "Гайд по раскидкам гранат": "Grenade lineup guide", "Раскидки": "Lineups", "Тренировка": "Training",
    "Смоки, молотовы и флешки по картам. Раскидки открываются на": "Smokes, molotovs and flashes by map. Lineups open on",
    "Карты игрока": "Maps of", "идут первыми.": "come first.",
    "Твоя карта": "Your map", "Карта пула": "Map pool", "Матчей:": "Matches:", "победы": "wins",
    "Нет матчей в выбранной статистике": "No matches in your stats",
    "Как учить раскидки": "How to learn lineups",
    "Выбери 2–3 карты": "Pick 2–3 maps",
    "Начни с трёх карт, которые играешь чаще всего: они отмечены оранжевым.": "Start with the three maps you play most: they are highlighted in orange.",
    "По 3 гранаты на позицию": "3 grenades per position",
    "На каждой карте выучи смок, флешку и молотов для своей обычной позиции за T и за CT.": "On each map learn a smoke, a flash and a molotov for your usual position on T and CT.",
    "Отработай на пустом сервере": "Practise on an empty server",
    "Каждую раскидку повтори 10 раз подряд, пока она не будет получаться без подсказки.": "Repeat each lineup 10 times in a row until you can do it without hints.",
    "Используй в матчах": "Use them in matches",
    "Следующие 10 матчей бросай выученные гранаты в каждом раунде, где есть деньги на полный набор.": "For the next 10 matches throw the lineups you learned in every round you can afford full utility.",
    "Проверь результат": "Check the result",
    "Через 10 матчей открой «Сравнение → Два периода» и посмотри на урон гранатами и успешность флешек.": "After 10 matches open «Compare → Two periods» and look at utility damage and flash success.",

    // заголовки вкладок
    "Поиск игрока · FaceitStats": "Player search · FaceitStats", "Дашборд игрока · FaceitStats": "Player dashboard · FaceitStats",
    "История матчей · FaceitStats": "Match history · FaceitStats",

    // аккаунт
    "Вход · FaceitStats": "Sign in · FaceitStats", "Личный кабинет · FaceitStats": "Account · FaceitStats",
    "Войти": "Sign in", "Выйти": "Sign out", "Вход": "Sign in", "Регистрация": "Sign up",
    "Зарегистрироваться": "Create account", "Создать аккаунт": "Create an account", "С возвращением": "Welcome back",
    "Логин": "Username", "Пароль": "Password", "Пароль ещё раз": "Repeat password", "Ваш пароль": "Your password",
    "Не короче 8 символов": "At least 8 characters", "Показать пароль": "Show password",
    "Аккаунт нужен для ИИ-тренера: разборы и сохранённые игроки будут только вашими и доступны с любого устройства.":
      "An account is needed for the AI coach: your reviews and saved players stay private and available on any device.",
    "Войдите, чтобы открыть статистику, свои ИИ-разборы и сохранённых игроков.": "Sign in to open stats, your AI reviews and saved players.",
    "Статистика FACEIT, сравнение игроков и ИИ-тренер доступны после регистрации. Разборы и сохранённые игроки будут только вашими.":
      "FACEIT stats, player comparison and the AI coach are available after sign-up. Your reviews and saved players stay private.",
    "Войдите в аккаунт, чтобы пользоваться сайтом": "Sign in to use the site",
    "Логин: латинские буквы, цифры, точка, _ или -. Пароль храним только в виде хэша.":
      "Username: Latin letters, digits, dot, _ or -. We store only a hash of your password.",
    "Логин: от 3 до 32 символов, латинские буквы, цифры, точка, _ или -": "Username: 3 to 32 characters, Latin letters, digits, dot, _ or -",
    "Пароль должен быть не короче 8 символов": "Password must be at least 8 characters",
    "Пароли не совпадают": "Passwords do not match", "Неверный логин или пароль": "Wrong username or password",
    "Такой логин уже занят, выберите другой": "This username is taken, choose another one",
    "Пароль не должен совпадать с логином": "Password must differ from the username", "Пароль слишком простой": "Password is too simple",
    "Личный кабинет": "Account", "Аккаунт с": "Member since", "ИИ-разборов сохранено": "AI reviews saved",
    "Мои разборы": "My reviews", "Вопросов к ИИ сегодня": "AI questions today", "Сохранённых игроков": "Saved players",
    "Сохранённые игроки": "Saved players", "Мои игроки": "My players", "Личный кабинет →": "Account →",
    "Звёздочка ☆ на странице игрока": "Star ☆ on a player page", "Мой ник на FACEIT": "My FACEIT nickname",
    "Ваш ник на FACEIT": "Your FACEIT nickname", "Сохранить": "Save", "Сохранён": "Saved", "Сохранено": "Saved",
    "Мой дашборд": "My dashboard", "Ник подставляется в ИИ-тренер и открывается одной кнопкой.": "The nickname is used in the AI coach and opens in one click.",
    "Пока никого": "Nobody yet", "Откройте игрока и нажмите «Сохранить», чтобы он появился здесь.": "Open a player and press «Save» to see them here.",
    "ещё не загружен": "not loaded yet", "сохранён": "saved",
    "Смена пароля": "Change password", "Текущий пароль": "Current password", "Новый пароль (от 8 символов)": "New password (8+ characters)",
    "Сменить пароль": "Change password", "Пароль изменён": "Password changed",
    "После смены пароля другие устройства выйдут из аккаунта.": "After a password change other devices are signed out.",
    "Безопасность": "Security", "Активных входов": "Active sessions", "Выйти на других устройствах": "Sign out other devices",
    "Другие устройства вышли из аккаунта": "Other devices were signed out",
    "Удалить аккаунт": "Delete account", "Удалить навсегда": "Delete forever", "Пароль для подтверждения": "Password to confirm",
    "Аккаунт, разборы и сохранённые игроки удалятся навсегда. Статистика игроков на сайте останется.":
      "Your account, reviews and saved players will be deleted forever. Player stats on the site stay.",
    "Точно удалить аккаунт? Это нельзя отменить.": "Delete the account? This cannot be undone.",
    "Игрок сохранён в личном кабинете": "Player saved to your account", "Игрок убран из сохранённых": "Player removed from saved",
    "Убрать из сохранённых": "Remove from saved", "Сохранить игрока в личный кабинет": "Save player to your account",
    "Удалить разбор": "Delete review", "Удалить этот разбор?": "Delete this review?",
    "Войдите, чтобы пользоваться ИИ-тренером": "Sign in to use the AI coach",
    "Разборы сохраняются в личном кабинете: они доступны только вам и с любого устройства.":
      "Reviews are saved to your account: only you can see them, on any device.",
    "Войдите в аккаунт, чтобы пользоваться ИИ-тренером и сохранять разборы.": "Sign in to use the AI coach and save reviews.",
    "Войдите в аккаунт, чтобы пользоваться этой функцией": "Sign in to use this feature",
    "Чтобы задать вопрос ИИ-тренеру, войдите в аккаунт: разборы сохраняются в личном кабинете и доступны только вам.":
      "Sign in to ask the AI coach: reviews are saved to your account and visible only to you.",
    "Войти или зарегистрироваться": "Sign in or sign up",
    "Отвечаю только про CS2 и FACEIT: статистика, карты, матчи, тренировки.": "I only answer about CS2 and FACEIT: stats, maps, matches, practice.",
    "Спросите про свою игру в CS2…": "Ask about your CS2 games…",
    "Задайте вопрос про свою игру в CS2: ответ сохранится в личном кабинете с инсайтами и рекомендациями.":
      "Ask about your CS2 games: the answer is saved to your account with insights and tips.",
    "Задайте первый вопрос: разборы хранятся в вашем аккаунте.": "Ask your first question: reviews are stored in your account.",
    "Осталось сегодня": "Left today", "Такого разбора нет в вашем аккаунте.": "There is no such review in your account.",
    "Разбор недоступен.": "Review unavailable.",
    "Слишком много вопросов подряд. Подождите минуту": "Too many questions in a row. Wait a minute",
    "Слишком много попыток входа. Подождите 15 минут": "Too many sign-in attempts. Wait 15 minutes",
    "Слишком частое обновление. Подождите минуту": "Refreshing too often. Wait a minute",
    "База данных временно недоступна. Попробуйте через минуту.": "The database is temporarily unavailable. Try again in a minute.",
    "Что-то пошло не так на сервере. Попробуйте ещё раз.": "Something went wrong on the server. Please try again.",
  };

  const LANG = App.lang;
  App.t = (s) => (LANG === "en" ? translate(String(s)) : String(s));
  App.tExact = (s) => (LANG === "en" && EN[s]) || s;
  if (LANG !== "en") return;

  const CYR = /[А-Яа-яЁё]/;
  const dict = new Map();
  for (const [ru, en] of Object.entries(EN)) {
    dict.set(ru, en);
    const up = ru.charAt(0).toUpperCase() + ru.slice(1);
    const low = ru.charAt(0).toLowerCase() + ru.slice(1);
    if (!dict.has(up) && !(up in EN)) dict.set(up, en.charAt(0).toUpperCase() + en.slice(1));
    if (!dict.has(low) && !(low in EN)) dict.set(low, en.charAt(0).toLowerCase() + en.slice(1));
  }
  const keys = [...dict.keys()].sort((a, b) => b.length - a.length)
    .map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const RE = new RegExp(`(?<![А-Яа-яЁё])(?:${keys.join("|")})(?![А-Яа-яЁё])`, "g");

  function translate(s) {
    if (!CYR.test(s)) return s;
    // «12 с» в счётчике ожидания — секунды, а не предлог
    s = s.replace(/(\d) ?с(?![А-Яа-яЁё])/g, "$1 s");
    return s.replace(RE, (m) => dict.get(m) ?? m);
  }

  const SKIP = "script,style,textarea,[data-no-i18n]";
  const ATTRS = ["placeholder", "title", "aria-label", "data-tip"];

  function walk(node) {
    if (node.nodeType === 3) {
      const p = node.parentElement;
      if (p && !p.closest(SKIP) && CYR.test(node.nodeValue)) {
        const t = translate(node.nodeValue);
        if (t !== node.nodeValue) node.nodeValue = t;
      }
      return;
    }
    if (node.nodeType !== 1 || node.closest("[data-no-i18n]")) return;
    for (const a of ATTRS) {
      const v = node.getAttribute(a);
      if (v && CYR.test(v)) node.setAttribute(a, translate(v));
    }
    if (/^(SCRIPT|STYLE|TEXTAREA)$/.test(node.tagName)) return;
    for (const c of node.childNodes) walk(c);
  }

  document.documentElement.lang = "en";
  walk(document.documentElement);
  document.title = translate(document.title);

  new MutationObserver((list) => {
    for (const m of list) {
      if (m.type === "characterData") walk(m.target);
      else if (m.type === "attributes") walk(m.target);
      else m.addedNodes.forEach(walk);
    }
    if (CYR.test(document.title)) document.title = translate(document.title);
  }).observe(document.documentElement, {
    childList: true, subtree: true, characterData: true,
    attributes: true, attributeFilter: ATTRS,
  });

  // всплывающие окна браузера тоже переводим
  const nativeConfirm = window.confirm.bind(window);
  window.confirm = (msg) => nativeConfirm(translate(String(msg)));
})();
