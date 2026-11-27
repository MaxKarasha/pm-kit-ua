# Зміни

Формат — [Keep a Changelog](https://keepachangelog.com/uk/1.1.0/), версії — [SemVer](https://semver.org/lang/uk/).

## [0.2.1] — 2026-11-27

### Змінено

- README переписано без тире-зʼєднувачів; evals повторено по 3 запуски (тріаж: зі скілами 3/3, без — 0/3).
- `tools/validate_skills.py` ловить опис без лапок із «: » чи « #», який відкидають строгі YAML-парсери
  (`npx skills`, skills.sh).

## [0.2.0] — 2026-11-27

Найкращі ідеї з інших PM-наборів і практик (Linear Triage Intelligence, Jira Rovo, Itamar Gilad,
Teresa Torres, ProdPad, Monte Carlo forecasting).

### Додано

- **backlog-triage:** перевірка нової задачі перед створенням — `backlog.py check --title "…"`;
  три вердикти для пар «дублікат / повʼязана / не повʼязана» з однорядковою причиною й спільними
  словами («редагування ≈ edit»); схожість за символьними n-грамами TF-IDF (стійка до закінчень і
  помилок) разом із синонімами; переказ «відомо / припускаю / бракує / суперечить» перед тріажем.
- **prioritization-frameworks:** упевненість з доказів (Evidence Score Гілада, колонка `evidence`)
  з попередженням, якщо вказана впевненість вища; перевірки RICE (шкала впливу, «місячні ставки»,
  охоплення без джерела); лінія ємності `--capacity`; дерево можливостей (Opportunity Solution Tree).
- **roadmap-update:** прогноз Монте-Карло `forecast.py` (`when` / `howmany`, P50 / P85 / P95, ріст обсягу);
  перевірка Now/Next/Later перед показом; журнал змін роадмапу з фіксованими полями.
- Трекери: інструменти MCP-сервера ClickUp, перевірений ендпоінт `POST /task/{id}/merge`, попередження,
  що обʼєднання незворотне; справжній вік у статусі через `time_in_status`.
- Evals (`evals/`): 3 кейси, зокрема негативний; результати в `evals/RESULTS.md`.

## [0.1.0] — 2026-11-27

Перший випуск.

### Додано

- **backlog-triage** — шість кроків тріажу, журнал рішень з причинами й датами перегляду, сітка
  серйозність × частота, політика старіння, робота з ClickUp, Jira, GitLab, GitHub, Linear.
  Скрипт `backlog.py`: кандидати в дублікати (зокрема англійською й синонімами), старі задачі, зведення;
  CSV і JSON з API.
- **prioritization-frameworks** — вибір фреймворку за ситуацією, формули й пастки девʼяти фреймворків.
  Скрипт `score.py`: RICE, ICE, Opportunity Score, WSJF, CD3, цінність × зусилля, класифікація Кано;
  задачі з неповними даними — у «не оцінено».
- **roadmap-update** — Now/Next/Later, квартальні теми, OKR, роадмап на результатах; ємність, залежності,
  «що змінилося», повідомлення стейкхолдерам; запис у трекер лише після згоди.
- Плагін Claude Code, маркетплейс, CI (тести на Linux і Windows, вичитка документації ukr-lint).

[0.2.1]: https://github.com/MaxKarasha/pm-kit-ua/releases/tag/v0.2.1
[0.2.0]: https://github.com/MaxKarasha/pm-kit-ua/releases/tag/v0.2.0
[0.1.0]: https://github.com/MaxKarasha/pm-kit-ua/releases/tag/v0.1.0
