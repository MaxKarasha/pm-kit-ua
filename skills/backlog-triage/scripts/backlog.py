#!/usr/bin/env python3
"""backlog — допомога в розборі беклогу: кандидати в дублікати, старі задачі, зведення.
Читає CSV або JSON-експорт з ClickUp, Jira, GitLab, GitHub, Linear чи власну таблицю.

    backlog.py dupes backlog.csv               # групи схожих задач з вердиктом пари (кандидати; рішення за людиною)
    backlog.py check backlog.csv --title "Імпорт з Excel"   # чи є вже така задача — перед створенням нової
    backlog.py aging backlog.csv --days 90     # давно не чіпані задачі
    backlog.py stats backlog.csv               # скільки, яких типів і статусів, без джерела, без автора
    backlog.py dupes export.csv --map "id=Task ID,title=Task Name,description=Task Content"
    ... --format json                          # для обробки
    ... --today 2026-07-01                     # «сьогодні» для розрахунку віку

Колонки знаходяться самі (id, title/name/summary, description, reporter/author, created, updated, status, votes);
інакше --map. Лише стандартний Python 3.10+.
"""
import argparse
import csv
import datetime as dt
import json
import math
import re
import sys
from collections import Counter
from difflib import SequenceMatcher

__version__ = '0.2.1'

ALIASES = {
    'id': ['id', 'task id', 'task_id', 'key', 'issue key', 'iid', 'number', 'identifier', '#'],
    'title': ['title', 'name', 'task name', 'summary', 'subject', 'назва', 'заголовок'],
    'description': ['description', 'task content', 'text_content', 'content', 'body', 'details', 'опис'],
    'reporter': ['reporter', 'author', 'creator', 'created by', 'requester', 'автор', 'заявник', 'джерело'],
    'created': ['created', 'date created', 'date_created', 'created at', 'created_at', 'createdat', 'створено', 'дата'],
    'updated': ['updated', 'date updated', 'date_updated', 'updated at', 'updated_at', 'updatedat', 'last updated', 'оновлено'],
    'status': ['status', 'state', 'статус'],
    'votes': ['votes', 'upvotes', 'reactions', 'голоси', 'likes'],
    'labels': ['labels', 'tags', 'мітки', 'теги'],
    'type': ['type', 'issue type', 'issuetype', 'task type', 'тип', 'kind'],
}

# Слова, що в беклозі означають те саме. Кожна група стає одним «поняттям» при порівнянні.
SYNONYMS = [
    {'масов', 'bulk', 'багат', 'multi', 'multiselect', 'select', 'кількох', 'кілька', 'груп', 'пакетн', 'batch', 'одразу', 'once'},
    {'темн', 'dark', 'нічн', 'night'},
    {'експорт', 'export', 'вивантаж', 'скачу', 'скача', 'завантаж', 'download', 'csv', 'excel', 'xlsx'},
    {'вхід', 'вход', 'логін', 'login', 'auth', 'sign', 'автентиф', 'авториз'},
    {'повільн', 'slow', 'довго', 'гальму', 'lag', 'performance', 'швидкод'},
    {'помилк', 'error', 'падає', 'crash', 'не працює', 'broken', 'збій', 'fail'},
    {'мобільн', 'mobile', 'ios', 'android', 'застосун', 'app'},
    {'редагув', 'edit', 'змінюв', 'змінит', 'change'},
    {'замовлен', 'order', 'orders'},
    {'статус', 'status', 'state'},
    {'звіт', 'report', 'reports'},
]
STOP = set('і й та а але або чи що як для на в у з із зі до від по при це цей ця ці не ні є бути '
           'the a an and or to of in on for with is are be it this that не треба потрібно хочемо '
           'можна дуже коли якщо щоб також ще вже'.split())
WORD = re.compile(r"[a-zа-яіїєґ0-9ʼ'’]+", re.I)
# заявник — не людина: спільна скринька, система моніторингу, бот
NON_PERSON = re.compile(r"(?:^|\s|\()(?:support|help|info|noreply|no-reply|sales|admin)@|моніторинг|monitoring|sentry|datadog|"
                        r"newrelic|grafana|alert|bot\b|бот\b|система|system", re.I)


def stem(w):
    w = w.lower().replace("'", '').replace('’', '').replace('ʼ', '')
    for group_id, group in enumerate(SYNONYMS):
        for root in group:
            if w.startswith(root):
                return f'#{group_id}'
    return w[:5] if len(w) > 5 else w


def concepts(text):
    return {stem(w) for w in WORD.findall(text or '') if w.lower() not in STOP and len(w) > 2}


def flat(v):
    """Вкладені поля API: status.status, creator.username, author.login, labels[].name → рядок."""
    if isinstance(v, dict):
        for k in ('username', 'login', 'name', 'status', 'displayName', 'emailAddress', 'value'):
            if isinstance(v.get(k), str):
                return v[k]
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return ', '.join(flat(x) for x in v)
    return '' if v is None else str(v)


def load(path, mapping=None):
    if path == '-':
        raw = sys.stdin.read()
    else:
        raw = open(path, encoding='utf-8-sig').read()
    if raw.lstrip().startswith(('[', '{')):
        data = json.loads(raw)
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [data])
        rows = [{k: flat(v) for k, v in r.items()} for r in data]
    else:
        dialect = csv.Sniffer().sniff(raw[:4096], delimiters=',;\t') if raw.strip() else csv.excel
        rows = list(csv.DictReader(raw.splitlines(), dialect=dialect))
    if not rows:
        return []
    cols = {c.lower().strip(): c for c in rows[0].keys() if c}
    resolved = {}
    for field, names in ALIASES.items():
        for n in names:
            if n in cols:
                resolved[field] = cols[n]
                break
    for pair in (mapping or '').split(','):
        if '=' in pair:
            k, v = pair.split('=', 1)
            resolved[k.strip()] = v.strip()
    items = []
    for i, r in enumerate(rows, 1):
        it = {f: (str(r.get(c) or '').strip()) for f, c in resolved.items()}
        it.setdefault('id', str(i))
        it['id'] = it['id'] or str(i)
        it['_raw'] = r
        items.append(it)
    return items


def parse_date(s):
    if not s:
        return None
    s = s.strip()
    if s.isdigit() and len(s) >= 12:                       # мілісекунди (ClickUp API)
        return dt.datetime.fromtimestamp(int(s) / 1000, dt.timezone.utc).date()
    for fmt in ('%Y-%m-%d', '%d.%m.%Y', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d'):
        try:
            return dt.datetime.strptime(s[:10], fmt).date()
        except ValueError:
            pass
    try:
        return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).date()
    except ValueError:
        return None


def char_ngrams(text, n_min=3, n_max=4):
    """Символьні n-грами слів: стійкі до українських закінчень («редагування» ~ «редагувати») і помилок."""
    grams = Counter()
    for w in WORD.findall((text or '').lower()):
        if w in STOP or len(w) < 3:
            continue
        w = f' {w} '
        for n in range(n_min, n_max + 1):
            for i in range(len(w) - n + 1):
                grams[w[i:i + n]] += 1
    return grams


class TfidfIndex:
    """TF-IDF за символьними n-грамами (назва важить удвічі), косинусна схожість. Лише stdlib."""

    def __init__(self, items):
        self.vecs = []
        df = Counter()
        raw = []
        for it in items:
            c = char_ngrams(it.get('title', ''))
            c = Counter({k: v * 2 for k, v in c.items()}) + char_ngrams(it.get('description', ''))
            raw.append(c)
            df.update(c.keys())
        n = len(items) or 1
        self.idf = {g: math.log((n + 1) / (d + 1)) + 1 for g, d in df.items()}
        for c in raw:
            self.vecs.append(self._norm(c))

    def _norm(self, c):
        v = {g: tf * self.idf.get(g, math.log(len(self.vecs) + 2) + 1) for g, tf in c.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {g: x / norm for g, x in v.items()}

    def vector(self, item):
        c = char_ngrams(item.get('title', ''))
        return self._norm(Counter({k: v * 2 for k, v in c.items()}) + char_ngrams(item.get('description', '')))

    @staticmethod
    def cosine(a, b):
        if len(a) > len(b):
            a, b = b, a
        return sum(x * b.get(g, 0.0) for g, x in a.items())


def shared_terms(a, b):
    """Спільні поняття двох задач словами з самих задач: «редагування ≈ edit» — пояснення схожості."""
    def words(it):
        m = {}
        for w in WORD.findall(f"{it.get('title', '')} {it.get('description', '')}"):
            if w.lower() not in STOP and len(w) > 2:
                m.setdefault(stem(w), w.lower())
        return m
    wa, wb = words(a), words(b)
    out = []
    for c in wa:
        if c in wb:
            out.append(wa[c] if wa[c] == wb[c] else f'{wa[c]} ≈ {wb[c]}')
    return out[:5]


def verdict(score):
    return 'duplicate' if score >= 0.45 else 'related' if score >= 0.25 else 'unrelated'


VERDICT_UK = {'duplicate': 'ймовірний дублікат', 'related': 'повʼязана', 'unrelated': 'не повʼязана'}


def similarity(a, b, cos=None):
    ca = concepts(a.get('title', '')) | concepts(a.get('description', ''))
    cb = concepts(b.get('title', '')) | concepts(b.get('description', ''))
    ta, tb = concepts(a.get('title', '')), concepts(b.get('title', ''))
    if not ca or not cb:
        return 0.0
    jac = len(ca & cb) / len(ca | cb)
    tjac = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    seq = SequenceMatcher(None, a.get('title', '').lower(), b.get('title', '').lower()).ratio()
    shared_syn = sum(1 for c in ca & cb if c.startswith('#'))
    lexical = max(jac, tjac) * 0.6 + seq * 0.2 + min(shared_syn, 2) * 0.1
    if cos is None:
        return round(lexical, 3)
    # n-грами ловлять інші форми слова, поняття — синоніми й переклад; беремо зважене
    return round(max(lexical, 0.5 * lexical + 0.5 * cos), 3)


def cmd_dupes(items, threshold):
    pairs = []
    idx = TfidfIndex(items)
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            s = similarity(items[i], items[j], idx.cosine(idx.vecs[i], idx.vecs[j]))
            if s >= threshold:
                pairs.append((s, i, j))
    parent = list(range(len(items)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for s, i, j in sorted(pairs, reverse=True):
        parent[find(i)] = find(j)
    groups = {}
    for s, i, j in pairs:
        g = groups.setdefault(find(i), {'items': set(), 'pairs': []})
        g['items'] |= {i, j}
        g['pairs'].append((items[i]['id'], items[j]['id'], s, verdict(s), shared_terms(items[i], items[j])))
    out = []
    for g in groups.values():
        members = sorted(g['items'], key=lambda k: (parse_date(items[k].get('created')) or dt.date.max, k))
        out.append({
            'primary_candidate': items[members[0]]['id'],
            'items': [{'id': items[k]['id'], 'title': items[k].get('title', ''), 'reporter': items[k].get('reporter', ''),
                       'created': str(parse_date(items[k].get('created')) or items[k].get('created', ''))} for k in members],
            'reporters': len({items[k].get('reporter', '') or f'?{k}' for k in members}),
            'votes': sum(int(v) for v in (items[k].get('votes', '') for k in members) if str(v).strip().isdigit()),
            'max_similarity': max(p[2] for p in g['pairs']),
            'pairs': [{'a': a, 'b': b, 'similarity': sc, 'verdict': v, 'shared': sh} for a, b, sc, v, sh in g['pairs']],
        })
    out.sort(key=lambda g: -g['max_similarity'])
    return out


def cmd_check(items, new, top=5):
    """Перевірка нової задачі перед створенням: найсхожіші наявні з вердиктом і причиною."""
    idx = TfidfIndex(items)
    qv = idx.vector(new)
    res = []
    for it, v in zip(items, idx.vecs):
        s = similarity(new, it, idx.cosine(qv, v))
        if s >= 0.15:
            res.append({'id': it['id'], 'title': it.get('title', ''), 'status': it.get('status', ''),
                        'similarity': s, 'verdict': verdict(s), 'shared': shared_terms(new, it)})
    res.sort(key=lambda r: -r['similarity'])
    return res[:top]


def cmd_aging(items, days, today):
    res = []
    if items and not any(it.get('updated') for it in items):
        print('Увага: дати останньої зміни немає (колонка updated) — вік рахую від дати створення.', file=sys.stderr)
    for it in items:
        d = parse_date(it.get('updated')) or parse_date(it.get('created'))
        if d is None:
            res.append({'id': it['id'], 'title': it.get('title', ''), 'age_days': None, 'note': 'немає дати'})
        elif (today - d).days > days:
            res.append({'id': it['id'], 'title': it.get('title', ''), 'age_days': (today - d).days, 'last': d.isoformat()})
    res.sort(key=lambda r: -(r['age_days'] or 10 ** 6))
    return res


def cmd_stats(items, today):
    def count(field):
        c = {}
        for it in items:
            c[it.get(field) or '—'] = c.get(it.get(field) or '—', 0) + 1
        return dict(sorted(c.items(), key=lambda kv: -kv[1]))
    no_reporter = [it['id'] for it in items if not it.get('reporter') or it['reporter'].lower() in ('невідомо', 'unknown', '-', '?')]
    impersonal = [it['id'] for it in items if it['id'] not in no_reporter and NON_PERSON.search(it.get('reporter', ''))]
    present = {k for it in items for k, v in it.items() if v and not k.startswith('_')}
    missing = [f for f in ALIASES if f not in present]
    no_desc = [it['id'] for it in items if len(it.get('description', '')) < 15]
    ages = [(today - d).days for d in (parse_date(it.get('created')) for it in items) if d]
    return {'total': len(items), 'status': count('status') if any('status' in it for it in items) else {},
            'type': count('type') if any('type' in it for it in items) else {},
            'no_reporter': no_reporter, 'impersonal_reporter': impersonal, 'missing_columns': missing,
            'thin_description': no_desc,
            'median_age_days': sorted(ages)[len(ages) // 2] if ages else None,
            'columns_found': sorted(k for k in items[0] if not k.startswith('_')) if items else []}


def main(argv=None):
    ap = argparse.ArgumentParser(prog='backlog', description='Допомога в розборі беклогу.')
    ap.add_argument('command', choices=['dupes', 'check', 'aging', 'stats'])
    ap.add_argument('file', help='CSV або JSON; «-» — stdin')
    ap.add_argument('--title', help='check: назва нової задачі')
    ap.add_argument('--description', default='', help='check: опис нової задачі')
    ap.add_argument('--map', help='відповідність колонок: "id=Task ID,title=Task Name"')
    ap.add_argument('--threshold', type=float, default=0.3, help='поріг схожості для dupes (0–1, типово 0.3)')
    ap.add_argument('--days', type=int, default=90, help='поріг віку для aging (типово 90)')
    ap.add_argument('--today', help='дата «сьогодні» (РРРР-ММ-ДД)')
    ap.add_argument('--format', choices=['text', 'json'], default='text')
    ap.add_argument('--version', action='version', version=f'backlog {__version__}')
    a = ap.parse_args(argv)
    items = load(a.file, a.map)
    today = parse_date(a.today) if a.today else dt.date.today()
    if a.command == 'dupes':
        res = cmd_dupes(items, a.threshold)
    elif a.command == 'check':
        if not a.title:
            ap.error('check потребує --title "назва нової задачі"')
        res = cmd_check(items, {'title': a.title, 'description': a.description})
    elif a.command == 'aging':
        res = cmd_aging(items, a.days, today)
    else:
        res = cmd_stats(items, today)
    if a.format == 'json':
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if a.command == 'dupes':
        if not res:
            print('Кандидатів у дублікати не знайдено.')
        for g in res:
            votes = f", голосів: {g['votes']}" if g['votes'] else ''
            print(f"Група (схожість до {g['max_similarity']}, різних заявників: {g['reporters']}{votes}), "
                  f"основна — найстаріша {g['primary_candidate']}:")
            for it in g['items']:
                print(f"  {it['id']:<10} {it['title'][:60]:<60} {it['reporter'][:28]:<28} {it['created']}")
            for p in g['pairs']:
                print(f"    {p['a']} ~ {p['b']}: {p['similarity']} → {VERDICT_UK[p['verdict']]}"
                      + (f"; спільне: {', '.join(p['shared'])}" if p['shared'] else ''))
        print('\nЦе кандидати. Для кожної пари винеси вердикт сам: дублікат (обʼєднати), повʼязана (звʼязати) чи ні,'
              ' з одним рядком причини: однаковий симптом, та сама частина продукту, той самий запит іншими словами.')
    elif a.command == 'check':
        if not res:
            print('Схожих задач не знайдено — можна створювати нову.')
        for r in res:
            print(f"  {r['id']:<10} {r['similarity']:<6} {VERDICT_UK[r['verdict']]:<20} {r['title'][:60]}"
                  + (f"  (спільне: {', '.join(r['shared'])})" if r['shared'] else ''))
    elif a.command == 'aging':
        basis = 'не чіпали' if any(it.get('updated') for it in items) else 'створено'
        print(f'{basis.capitalize()} понад {a.days} днів тому: {len(res)}')
        for r in res:
            print(f"  {r['id']:<10} {str(r['age_days'] if r['age_days'] is not None else '?'):>5} дн.  {r['title'][:70]}")
    else:
        print(f"Задач: {res['total']}. Медіанний вік: {res['median_age_days']} дн.")
        print(f"Знайдені колонки: {', '.join(res['columns_found'])}")
        if res['status']:
            print('Статуси: ' + ', '.join(f'{k} — {v}' for k, v in res['status'].items()))
        if res['type']:
            print('Типи: ' + ', '.join(f'{k} — {v}' for k, v in res['type'].items()))
        print(f"Немає колонок: {', '.join(res['missing_columns']) or '—'}")
        print(f"Без заявника: {', '.join(res['no_reporter']) or 'немає'}")
        print(f"Заявник — не людина (спільна скринька, моніторинг; знайди конкретну людину): "
              f"{', '.join(res['impersonal_reporter']) or 'немає'}")
        print(f"Опис коротший за 15 символів: {', '.join(res['thin_description']) or 'немає'}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
