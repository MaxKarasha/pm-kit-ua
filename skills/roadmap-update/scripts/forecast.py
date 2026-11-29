#!/usr/bin/env python3
"""forecast — прогноз Монте-Карло за фактичною пропускною здатністю команди (скільки задач закривали
щотижня). Замість «вміститься чи ні» дає ймовірності: P50, P85, P95.

    forecast.py when done.csv --items 25           # коли буде готово 25 задач?
    forecast.py howmany done.csv --weeks 6         # скільки задач встигнемо за 6 тижнів?
    ... --history 12        # скільки останніх тижнів брати (типово 12)
    ... --growth 1.2        # обсяг росте: задачі діляться, зʼявляються нові (×1,2)
    ... --today 2026-07-01 --seed 7 --format json

На вході — експорт закритих задач з датою закриття (колонки closed / date closed / date_done / resolved /
closed_at / completed / done; ClickUp, Jira, GitLab, GitHub, Linear). Лише стандартний Python 3.10+.

Модель припускає, що наступні тижні схожі на минулі: той самий склад команди, той самий розмір задач.
Якщо команда чи процес змінилися, бери історію лише після зміни.
"""
import argparse
import csv
import datetime as dt
import json
import math
import random
import sys

__version__ = '0.3.0'

CLOSED = ['closed', 'date closed', 'date_closed', 'date done', 'date_done', 'done', 'resolved', 'resolved at',
          'closed at', 'closed_at', 'closedat', 'completed', 'completed at', 'completedat', 'закрито', 'дата закриття']


def parse_date(s):
    s = str(s or '').strip()
    if not s:
        return None
    if s.isdigit() and len(s) >= 12:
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


def load_dates(path, column=None):
    raw = sys.stdin.read() if path == '-' else open(path, encoding='utf-8-sig').read()
    if raw.lstrip().startswith(('[', '{')):
        data = json.loads(raw)
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [data])
        rows = [{str(k).lower(): v for k, v in r.items()} for r in data]
    else:
        dialect = csv.Sniffer().sniff(raw[:4096], delimiters=',;\t')
        rows = [{str(k).lower().strip(): v for k, v in r.items() if k} for r in csv.DictReader(raw.splitlines(), dialect=dialect)]
    if not rows:
        return []
    col = column.lower() if column else next((c for c in CLOSED if c in rows[0]), None)
    if col is None:
        raise SystemExit(f'Не знайшов колонку з датою закриття. Є: {", ".join(rows[0])}. Вкажи --column.')
    return [d for d in (parse_date(r.get(col)) for r in rows) if d]


def weekly_throughput(dates, today, history):
    """Скільки задач закрито в кожному з останніх `history` повних тижнів (порожні тижні — нулі)."""
    start = today - dt.timedelta(days=today.weekday())          # понеділок поточного тижня
    weeks = [0] * history
    for d in dates:
        k = (start - d).days
        if k <= 0:
            continue                                             # поточний неповний тиждень не рахуємо
        idx = (k - 1) // 7
        if idx < history:
            weeks[history - 1 - idx] += 1
    return weeks


def pct(values, p):
    v = sorted(values)
    return v[min(len(v) - 1, max(0, math.ceil(p / 100 * len(v)) - 1))]


def simulate_when(tp, items, growth, trials, rng):
    if not any(tp):
        raise SystemExit('За обраний період не закрито жодної задачі — прогноз неможливий.')
    need = math.ceil(items * growth)
    res = []
    for _ in range(trials):
        done, weeks = 0, 0
        while done < need and weeks < 520:
            done += rng.choice(tp)
            weeks += 1
        res.append(weeks)
    return res


def simulate_howmany(tp, weeks, growth, trials, rng):
    return [math.floor(sum(rng.choice(tp) for _ in range(weeks)) / growth) for _ in range(trials)]


def main(argv=None):
    ap = argparse.ArgumentParser(prog='forecast', description='Прогноз Монте-Карло за пропускною здатністю.')
    ap.add_argument('mode', choices=['when', 'howmany'])
    ap.add_argument('file', help='CSV або JSON із закритими задачами; «-» — stdin')
    ap.add_argument('--items', type=int, help='when: скільки задач лишилося')
    ap.add_argument('--weeks', type=int, help='howmany: горизонт у тижнях')
    ap.add_argument('--history', type=int, default=12, help='тижнів історії (типово 12)')
    ap.add_argument('--growth', type=float, default=1.0, help='множник росту обсягу (типово 1.0)')
    ap.add_argument('--column', help='назва колонки з датою закриття')
    ap.add_argument('--today', help='РРРР-ММ-ДД')
    ap.add_argument('--trials', type=int, default=10000)
    ap.add_argument('--seed', type=int)
    ap.add_argument('--format', choices=['text', 'json'], default='text')
    ap.add_argument('--version', action='version', version=f'forecast {__version__}')
    a = ap.parse_args(argv)
    today = parse_date(a.today) if a.today else dt.date.today()
    rng = random.Random(a.seed)
    tp = weekly_throughput(load_dates(a.file, a.column), today, a.history)
    if a.mode == 'when':
        if not a.items:
            ap.error('when потребує --items N')
        sim = simulate_when(tp, a.items, a.growth, a.trials, rng)
        monday = today - dt.timedelta(days=today.weekday())
        out = {f'p{p}': {'weeks': pct(sim, p), 'date': str(monday + dt.timedelta(weeks=pct(sim, p)))} for p in (50, 85, 95)}
    else:
        if not a.weeks:
            ap.error('howmany потребує --weeks N')
        sim = simulate_howmany(tp, a.weeks, a.growth, a.trials, rng)
        # «щонайменше N з імовірністю p» — нижній хвіст
        out = {f'p{p}': pct(sim, 100 - p) for p in (50, 85, 95)}
    res = {'throughput_per_week': tp, 'mean_per_week': round(sum(tp) / len(tp), 2), 'forecast': out,
           'history_weeks': a.history, 'growth': a.growth}
    if a.format == 'json':
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(f"Закрито по тижнях (старі → нові): {tp}; у середньому {res['mean_per_week']} на тиждень.")
    if sum(1 for x in tp if x) < 4:
        print('Увага: менше 4 тижнів з закритими задачами — прогноз дуже грубий.')
    if a.mode == 'when':
        for p in (50, 85, 95):
            print(f"  з імовірністю {p} %: за {out[f'p{p}']['weeks']} тиж., до {out[f'p{p}']['date']}")
        print('Для зобовʼязань назовні бери P85, а не P50.')
    else:
        for p in (50, 85, 95):
            print(f"  з імовірністю {p} %: щонайменше {out[f'p{p}']} задач за {a.weeks} тиж.")
        print('У Now клади стільки, скільки виходить на P85.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
