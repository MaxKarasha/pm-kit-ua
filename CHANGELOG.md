# Зміни

Формат — [Keep a Changelog](https://keepachangelog.com/uk/1.1.0/), версії — [SemVer](https://semver.org/lang/uk/).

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

[0.1.0]: https://github.com/MaxKarasha/pm-kit-ua/releases/tag/v0.1.0
