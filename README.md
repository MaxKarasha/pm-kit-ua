# pm-kit-ua

Скіли продакт-менеджера українською для Claude Code, Codex, Cursor та інших агентів. Агент розбирає беклог,
обирає й рахує фреймворк пріоритизації й складає роадмап Now/Next/Later із задач у ClickUp, Jira, GitLab,
GitHub чи Linear.

Від звичайного запиту до ШІ це відрізняється тим, що кожне рішення записане з причиною, кожен бал
показано разом із вхідними даними й джерелом, у відкладеного є дата перегляду, а невідомі числа так і
лишаються невідомими, не перетворюючись на правдоподібні вигадки.

Коли джерела розходяться (продажі кажуть одне, білінг інше), агент не усереднює й не бере зручне число.
Для кожного поля є джерело правди: гроші — облікова система, охоплення — унікальні користувачі в аналітиці,
трудомісткість — розробник, який робитиме. Друге значення потрапляє в журнал разом із питанням до його
власника. Якщо розходяться гроші, умови договору чи безпека, рішення чекає підтвердження людини.

| Скіл | Що робить | Скажіть агентові |
|---|---|---|
| [**backlog-triage**](skills/backlog-triage/SKILL.md) | Обʼєднує дублікати з підрахунком заявників, класифікує, оцінює, веде журнал рішень «взяти / відкласти до дати / відхилити з причиною», закриває застарілі задачі | «Розгреби беклог з ClickUp» |
| [**prioritization-frameworks**](skills/prioritization-frameworks/SKILL.md) | Підказує, що рахувати: RICE, ICE, Opportunity Score, Кано, WSJF, CD3, MoSCoW, цінність × зусилля, зважена матриця; скрипт рахує й сортує | «RICE чи ICE для нашого беклогу? Порахуй» |
| [**roadmap-update**](skills/roadmap-update/SKILL.md) | Now/Next/Later, квартальні теми, OKR, роадмап на результатах; ємність команди, залежності, «що змінилося», повідомлення стейкхолдерам | «Онови роадмап: додаємо 2FA під тендер» |

## Встановлення

**Claude Code** (плагін):

```bash
claude plugin marketplace add MaxKarasha/pm-kit-ua
claude plugin install pm-kit-ua@pm-kit-ua
```

**Інші агенти** ([Agent Skills](https://agentskills.io)): `npx skills add MaxKarasha/pm-kit-ua`
або скопіюйте теки з `skills/` у теку скілів вашого агента.

Для роботи з ClickUp напряму підключіть офіційний MCP-сервер:

```bash
claude mcp add --transport http clickup https://mcp.clickup.com/mcp
```

Без нього підійде експорт CSV або API-токен. Як працювати з кожним трекером, описано в [trackers.md](skills/backlog-triage/references/trackers.md).

## Скрипти

Лише стандартний Python 3.10+, без мережі.

```bash
python3 skills/backlog-triage/scripts/backlog.py dupes examples/backlog.csv          # кандидати в дублікати
python3 skills/backlog-triage/scripts/backlog.py check examples/backlog.csv --title "Масова зміна статусу"  # чи є вже така
python3 skills/backlog-triage/scripts/backlog.py aging examples/backlog.csv --days 90
python3 skills/backlog-triage/scripts/backlog.py stats examples/backlog.csv
python3 skills/prioritization-frameworks/scripts/score.py rice examples/rice.csv     # бали + «не оцінено»
python3 skills/prioritization-frameworks/scripts/score.py kano examples/kano.csv     # категорії Кано, Better/Worse
python3 skills/prioritization-frameworks/scripts/score.py rice examples/rice.csv --capacity 5   # лінія ємності
python3 skills/roadmap-update/scripts/forecast.py howmany examples/done.csv --weeks 4          # Монте-Карло: P50/P85/P95
```

`backlog.py dupes` знаходить «Масове редагування замовлень», «Multi-select у таблиці замовлень» і «Bulk edit»
як одну групу з трьома заявниками. Для кожної пари він пропонує вердикт (дублікат, повʼязана чи не повʼязана)
і показує спільні слова («редагування ≈ edit»). Читає CSV-експорт і JSON з API ClickUp, Jira, GitLab, GitHub,
вкладені поля розгортає сам. Колонки з іншими назвами задаються через `--map`.

`score.py` не вигадує числа: задача без охоплення чи трудомісткості потрапляє в «не оцінено» з назвою поля.
Прикидки приймає діапазоном і дає бал «від–до»; упевненість може вивести з переліку доказів (Evidence Score
Ітамара Гілада) і попереджає, якщо вказана впевненість вища, ніж дають докази.

`forecast.py` замість «вміститься чи ні» дає ймовірності за фактичною пропускною здатністю команди:
«з імовірністю 85 % закриємо щонайменше 9 задач за 4 тижні».

Evals: на кейсі тріажу зі скілами 3/3, без скілів 0/3 ([RESULTS.md](evals/RESULTS.md)).

## Безпека трекера

Читати задачі агент може одразу. Статуси, коментарі, обʼєднання, закриття й листи заявникам він змінює
лише після того, як ви побачили точний список змін і погодили його. Токени не потрапляють у чат і файли проєкту.

## Разом з ukr-dev-kit

Відповіді заявникам і повідомлення про зміну роадмапу агент може прогнати через
[ukr-humanize](https://github.com/MaxKarasha/ukr-dev-kit), щоб вони не звучали як ШІ, і вичитати через ukr-proofread.

## Розробка

```bash
python3 -m unittest discover -s tests      # тести скриптів
python3 tools/validate_skills.py           # структура скілів і маніфестів
```

## Подяки й ліцензія

[MIT](LICENSE). Скіли написано українською наново, на основі відкритих напрацювань (деталі й ліцензії
в [NOTICE.md](NOTICE.md)):
[rampstackco/claude-skills](https://github.com/rampstackco/claude-skills) (backlog-triage, MIT),
[phuryn/pm-skills](https://github.com/phuryn/pm-skills) (prioritization-frameworks, outcome-roadmap, MIT),
[anthropics/knowledge-work-plugins](https://github.com/anthropics/knowledge-work-plugins) (roadmap-update, Apache-2.0).
