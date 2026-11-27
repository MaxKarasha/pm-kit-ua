# Як дістати задачі з трекера і як записати зміни

Порядок вибору: підключений MCP-сервер трекера → CLI трекера (`glab`, `gh`, `jira`) → API з токеном →
експорт CSV, який користувач вивантажить сам. `backlog.py` читає і CSV, і JSON з API (вкладені поля на
кшталт `status.status`, `creator.username`, `author.login` розгортає сам).

**Запис у трекер** (статус, коментар, обʼєднання, закриття) — лише після того, як користувач побачив і
підтвердив точний список змін. Токени не виводь у чат і не записуй у файли проєкту.

## ClickUp

**MCP (найзручніше):** офіційний сервер `https://mcp.clickup.com/mcp`.

```bash
claude mcp add --transport http clickup https://mcp.clickup.com/mcp   # далі вхід через OAuth у браузері
```

Якщо інструменти `clickup` підключені, бери задачі зі списку (List), про який каже користувач, разом із
закритими (вони потрібні для пошуку дублікатів), коментарями й власними полями (голоси, клієнт, сегмент).

**API v2 з особистим токеном** (`pk_…`, ClickUp → Settings → Apps). Токен — у змінній `CLICKUP_API_TOKEN`,
яку користувач задає сам.

```bash
H="Authorization: $CLICKUP_API_TOKEN"
curl -s -H "$H" https://api.clickup.com/api/v2/team                          # робочі простори (team_id)
curl -s -H "$H" https://api.clickup.com/api/v2/team/$TEAM/space               # простори
curl -s -H "$H" https://api.clickup.com/api/v2/space/$SPACE/folder            # теки зі списками
curl -s -H "$H" https://api.clickup.com/api/v2/space/$SPACE/list              # списки поза теками
curl -s -H "$H" "https://api.clickup.com/api/v2/list/$LIST/task?include_closed=true&subtasks=true&page=0" > p0.json
```

По 100 задач на сторінку; поки у відповіді `"last_page": false`, бери `page=1, 2…`. Дати — у мілісекундах
(скрипт їх розуміє).

Запис (після згоди):

```bash
curl -s -X POST -H "$H" -H "Content-Type: application/json" \
  -d '{"comment_text": "Обʼєднано з CU-104: той самий запит (масове редагування). Заявників тепер 3."}' \
  https://api.clickup.com/api/v2/task/$TASK/comment
curl -s -X PUT -H "$H" -H "Content-Type: application/json" -d '{"status": "closed"}' \
  https://api.clickup.com/api/v2/task/$TASK
```

Назви статусів у кожному списку свої: спершу подивись `status` у задачах цього списку. Обʼєднати картки
з перенесенням історії найпростіше в інтерфейсі ClickUp (меню задачі → Merge). Через API — коментар-посилання
на основну задачу й закриття дубліката.

**Експорт CSV:** список → ⋯ → Export → CSV. Колонки `Task ID`, `Task Name`, `Task Content`, `Status`,
`Date Created`, `Date Updated` скрипт знаходить сам. Власні поля (голоси, клієнт) потрапляють в окремі колонки.

## Jira

- **MCP:** Atlassian `https://mcp.atlassian.com/v1/mcp` (Jira й Confluence).
- **REST:** `GET /rest/api/3/search/jql?jql=project=ABC AND statusCategory!=Done&fields=summary,description,reporter,created,updated,status,issuetype,votes`
  з базовою автентифікацією `email:API-токен`.
- **Експорт:** Filters → Export → CSV (усі поля). Колонки `Issue key`, `Summary`, `Reporter`, `Created`, `Issue Type`, `Votes` знаходяться самі.

## GitLab (зокрема корпоративний)

```bash
glab api "projects/:id/issues?state=opened&per_page=100&page=1" > issues.json   # у теці репозиторію
glab api "groups/<група>/issues?state=opened&per_page=100" > issues.json        # уся група
```

Поля `iid`, `title`, `description`, `author.username`, `created_at`, `updated_at`, `upvotes`, `labels`.
Запис після згоди: `glab issue note <iid> -m "…"`, `glab issue close <iid>`, `glab issue update <iid> --label …`.

## GitHub

```bash
gh issue list --state open --limit 1000 \
  --json number,title,body,author,createdAt,updatedAt,labels,reactionGroups > issues.json
```

Запис після згоди: `gh issue comment`, `gh issue close <n> --reason "not planned"`, `gh issue edit --add-label`.
Дублікат: `gh issue close <n> --reason "duplicate"` (або коментар «Duplicate of #N»).

## Linear

MCP `https://mcp.linear.app/mcp`. Без нього — експорт CSV (Settings → Import/Export).

## Таблиця чи текст

Будь-яка таблиця з колонками на кшталт `id, title, description, reporter, created, votes`. Інші назви —
через `--map "id=Номер,title=Що просять,reporter=Хто"`. Вставлений у чат список збережи у CSV у тимчасовій теці й працюй з ним.
