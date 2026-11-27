#!/usr/bin/env python3
"""score — рахує пріоритети за обраним фреймворком і сортує. Задачі з неповними даними не отримують
вигаданого числа: вони йдуть у список «не оцінено» з назвою відсутнього поля.

    score.py rice items.csv          # reach, impact, confidence, effort
    score.py ice items.csv           # impact, confidence, ease
    score.py wsjf items.csv          # value, time_criticality, risk_reduction, job_size
    score.py opportunity items.csv   # importance, satisfaction [--scale 5|10|1]; customers — необовʼязково
    score.py cd3 items.csv           # cost_of_delay (за тиждень), duration (тижні)
    score.py value-effort items.csv  # value, effort (1–5) → квадрант
    score.py kano answers.csv        # feature, functional, dysfunctional — по рядку на відповідь респондента
    ... --format json | md           # типово md (таблиця Markdown)

Колонки шукаються за назвою англійською чи українською (reach/охоплення, effort/зусилля…).
Прикидку можна дати діапазоном «1-3»: бал буде «мін. – макс.». Колонки *_source переносяться в результат.
Лише стандартний Python 3.10+.
"""
import argparse
import csv
import json
import re
import sys

__version__ = '0.2.1'

ALIASES = {
    'id': ['id', 'key', 'task id', '#'],
    'title': ['title', 'name', 'task name', 'summary', 'feature', 'назва', 'задача', 'фіча'],
    'reach': ['reach', 'охоплення'],
    'impact': ['impact', 'вплив'],
    'confidence': ['confidence', 'впевненість'],
    'evidence': ['evidence', 'докази', 'evidence_types'],
    'effort': ['effort', 'зусилля', 'трудомісткість'],
    'ease': ['ease', 'легкість', 'простота'],
    'value': ['value', 'business_value', 'business value', 'bv', 'цінність'],
    'time_criticality': ['time_criticality', 'time criticality', 'tc', 'терміновість', 'критичність у часі'],
    'risk_reduction': ['risk_reduction', 'risk reduction', 'rr', 'rr_oe', 'rr|oe', 'зниження ризику'],
    'job_size': ['job_size', 'job size', 'size', 'розмір'],
    'importance': ['importance', 'важливість'],
    'satisfaction': ['satisfaction', 'задоволеність'],
    'customers': ['customers', 'users', 'клієнти', 'користувачі'],
    'cost_of_delay': ['cost_of_delay', 'cost of delay', 'cod', 'ціна затримки'],
    'duration': ['duration', 'weeks', 'тривалість', 'тижні'],
    'feature': ['feature', 'фіча', 'функція', 'title', 'name'],
    'functional': ['functional', 'функціональне', 'якщо є'],
    'dysfunctional': ['dysfunctional', 'дисфункціональне', 'якщо немає'],
}

NEEDS = {
    'rice': ['reach', 'impact', 'confidence', 'effort'],
    'ice': ['impact', 'confidence', 'ease'],
    'wsjf': ['value', 'time_criticality', 'risk_reduction', 'job_size'],
    'opportunity': ['importance', 'satisfaction'],
    'cd3': ['cost_of_delay', 'duration'],
    'value-effort': ['value', 'effort'],
}


# Evidence Score Ітамара Гілада: бали за типом доказу → рівень упевненості
EVIDENCE_POINTS = {
    'self': 0, 'власна': 0, 'переконання': 0, 'pitch': 0.1, 'презентація': 0.1, 'thematic': 0.2, 'тренд': 0.2,
    'opinion': 1, 'думка': 1, 'думки': 1, 'estimate': 5, 'plan': 5, 'оцінка': 5, 'план': 5,
    'anecdotal': 20, 'анекдот': 20, 'кілька': 20, 'заявники': 20, 'market': 100, 'ринок': 100, 'конкуренти': 100,
    'customer': 500, 'клієнти': 500, 'інтервʼю': 500, "інтерв'ю": 500, 'дослідження': 500, 'аналітика': 500,
    'test': 2000, 'тест': 2000, 'експеримент': 2000, 'a/b': 2000, 'прототип': 2000,
    'launch': 10000, 'запуск': 10000, 'бета': 10000,
}
EVIDENCE_BANDS = [(5, 'дуже низька', 0.5), (100, 'низька', 0.5), (500, 'нижче середньої', 0.5),
                  (2000, 'вище середньої', 0.8), (10000, 'висока', 1.0), (float('inf'), 'дуже висока', 1.0)]


def evidence_confidence(text):
    """«анекдот; клієнти; тест» → (бали, рівень, впевненість RICE)."""
    pts, unknown = 0.0, []
    for part in re.split(r'[;,+]', text or ''):
        w = part.strip().lower()
        if not w:
            continue
        key = next((k for k in EVIDENCE_POINTS if w.startswith(k)), None)
        if key is None:
            unknown.append(w)
        else:
            pts += EVIDENCE_POINTS[key]
    band, conf = next((b, c) for lim, b, c in EVIDENCE_BANDS if pts <= lim)
    return pts, band, conf, unknown


IMPACT_SCALE = {3, 2, 1, 0.5, 0.25}


def guardrails(fw, it):
    """Попередження RICE: шкала впливу, «місячні ставки», охоплення без джерела."""
    w = []
    if fw != 'rice':
        return w
    try:
        if 'impact' in it and not RANGE.match(str(it['impact'])) and num(it['impact']) not in IMPACT_SCALE:
            w.append(f"вплив {it['impact']} поза шкалою 3 / 2 / 1 / 0,5 / 0,25")
        if 'confidence' in it and not RANGE.match(str(it['confidence'])) and num(it['confidence'], pct=True) < 0.5:
            w.append('впевненість < 50 % — це «місячна ставка»: спершу дослідження чи експеримент')
    except ValueError:
        pass
    if 'reach' in it and not any(k.startswith('reach') for k in it.get('sources', {})):
        w.append('охоплення без джерела (додай колонку reach_source: період і звідки число)')
    return w


def read_rows(path):
    raw = sys.stdin.read() if path == '-' else open(path, encoding='utf-8-sig').read()
    if raw.lstrip().startswith('['):
        rows = json.loads(raw)
    else:
        dialect = csv.Sniffer().sniff(raw[:4096], delimiters=',;\t')
        rows = list(csv.DictReader(raw.splitlines(), dialect=dialect))
    out = []
    for i, r in enumerate(rows, 1):
        low = {str(k).lower().strip(): v for k, v in r.items() if k is not None}
        item = {'_row': i}
        for field, names in ALIASES.items():
            for n in names:
                if n in low and str(low[n]).strip() not in ('', '?', '-', '—', 'n/a', 'невідомо'):
                    item[field] = str(low[n]).strip()
                    break
        item['sources'] = {k: str(v).strip() for k, v in low.items()
                           if (k.endswith('_source') or k.endswith('_джерело') or k in ('source', 'джерело')) and str(v).strip()}
        item.setdefault('id', str(i))
        item.setdefault('title', item.get('feature', ''))
        if 'evidence' in item:
            pts, band, conf, unknown = evidence_confidence(item['evidence'])
            item['evidence_score'] = {'points': pts, 'level': band, 'unknown': unknown}
            if 'confidence' not in item:
                item['confidence'] = f'{conf:.0%}'
                item['confidence_from_evidence'] = True
            elif num(item['confidence'], pct=True) > conf + 1e-9 and not RANGE.match(item['confidence']):
                item.setdefault('warnings', []).append(
                    f"впевненість {item['confidence']} вища, ніж дають докази ({band}, {pts:g} б. → {conf:.0%})")
        out.append(item)
    return out


RANGE = re.compile(r'^\s*([\d.,]+%?)\s*[-–—]\s*([\d.,]+%?)\s*$')
INVERSE = {'effort', 'job_size', 'duration'}       # більше значення → менший бал


def score_items(fw, items, scale):
    """Як _score_plain, але значення-діапазон «1–3» дає бал від найгіршого до найкращого краю."""
    scored, unscored = [], []
    for it in items:
        ranged = [f for f in NEEDS[fw] if RANGE.match(str(it.get(f, '')))]
        if not ranged:
            s1, u1 = _score_plain(fw, [it], scale)
            scored += s1
            unscored += u1
            continue
        worst, best = dict(it), dict(it)
        for f in ranged:
            a, b = RANGE.match(it[f]).groups()
            lo, hi = sorted((a, b), key=lambda x: num(x))
            worst[f], best[f] = (hi, lo) if f in INVERSE else (lo, hi)
        (sw, uw), (sb, ub) = _score_plain(fw, [worst], scale), _score_plain(fw, [best], scale)
        if uw or ub:
            unscored += uw or ub
            continue
        scored.append({**it, 'score': sw[0]['score'], 'score_max': sb[0]['score'],
                       'calc': f"мін.: {sw[0]['calc']}; макс.: {sb[0]['calc']}"})
    scored.sort(key=lambda x: -x['score'])
    return scored, unscored


def num(v, pct=False):
    s = str(v).replace(',', '.').replace(' ', '').replace(' ', '')
    is_pct = s.endswith('%')
    x = float(s.rstrip('%'))
    if pct and (is_pct or x > 1):
        x /= 100
    return x


def _score_plain(fw, items, scale):
    scored, unscored = [], []
    for it in items:
        missing = [f for f in NEEDS[fw] if f not in it]
        if missing:
            unscored.append({**it, 'missing': missing})
            continue
        try:
            if fw == 'rice':
                r, i, c, e = num(it['reach']), num(it['impact']), num(it['confidence'], pct=True), num(it['effort'])
                s = r * i * c / e
                expl = f'{r:g} × {i:g} × {c:.0%} / {e:g}'
            elif fw == 'ice':
                i, c, e = num(it['impact']), num(it['confidence']), num(it['ease'])
                s = i * c * e
                expl = f'{i:g} × {c:g} × {e:g}'
            elif fw == 'wsjf':
                v, t, rr, j = (num(it[k]) for k in NEEDS['wsjf'])
                s = (v + t + rr) / j
                expl = f'({v:g} + {t:g} + {rr:g}) / {j:g}'
            elif fw == 'opportunity':
                imp, sat = num(it['importance']) / scale, num(it['satisfaction']) / scale
                if not (0 <= imp <= 1 and 0 <= sat <= 1):
                    raise ValueError(f'значення поза шкалою 0–{scale:g}: перевір --scale')
                s = imp * (1 - sat)
                expl = f'{imp:.2f} × (1 − {sat:.2f})'
                if 'customers' in it:
                    expl += f'; × {num(it["customers"]):g} клієнтів = {s * num(it["customers"]):.1f} (вплив для ICE)'
            elif fw == 'cd3':
                cod, d = num(it['cost_of_delay']), num(it['duration'])
                s = cod / d
                expl = f'{cod:g} / {d:g} тиж.'
            elif fw == 'value-effort':
                v, e = num(it['value']), num(it['effort'])
                quad = ('швидка перемога' if v >= 3 and e < 3 else 'велика ставка' if v >= 3 else
                        'заповнювач' if e < 3 else 'грошова яма')
                s = v / e
                expl = f'цінність {v:g}, зусилля {e:g} → {quad}'
        except (ValueError, ZeroDivisionError) as ex:
            unscored.append({**it, 'missing': [f'некоректне значення: {ex}']})
            continue
        scored.append({**it, 'score': round(s, 3), 'calc': expl})
    scored.sort(key=lambda x: -x['score'])
    return scored, unscored


# Kano: таблиця оцінки (рядок — відповідь на функціональне питання, стовпець — на дисфункціональне)
KANO_ANS = {'like': 0, 'подобається': 0, 'expect': 1, 'must-be': 1, 'очікую': 1, 'так має бути': 1,
            'neutral': 2, 'байдуже': 2, 'нейтрально': 2, 'live with': 3, 'tolerate': 3, 'терплю': 3, 'змирюся': 3,
            'dislike': 4, 'не подобається': 4}
KANO_TABLE = [
    # like  expect  neutral  tolerate dislike   ← дисфункціональне
    ['Q', 'A', 'A', 'A', 'O'],   # like
    ['R', 'I', 'I', 'I', 'M'],   # expect
    ['R', 'I', 'I', 'I', 'M'],   # neutral
    ['R', 'I', 'I', 'I', 'M'],   # tolerate
    ['R', 'R', 'R', 'R', 'Q'],   # dislike
]
KANO_UK = {'M': 'обовʼязкова (Must-be)', 'O': 'лінійна (One-dimensional)', 'A': 'захоплива (Attractive)',
           'I': 'байдужа (Indifferent)', 'R': 'зворотна (Reverse)', 'Q': 'сумнівна відповідь'}


def kano(rows):
    feats = {}
    for r in rows:
        f = r.get('feature') or r.get('title')
        try:
            cat = KANO_TABLE[KANO_ANS[r['functional'].lower()]][KANO_ANS[r['dysfunctional'].lower()]]
        except KeyError:
            cat = 'Q'
        feats.setdefault(f, {}).setdefault(cat, 0)
        feats[f][cat] += 1
    out = []
    for f, c in feats.items():
        n = sum(c.values())
        a, o, m, i = (c.get(k, 0) for k in 'AOMI')
        denom = a + o + m + i or 1
        main = max(c, key=lambda k: (c[k], k in 'MOA'))
        out.append({'feature': f, 'category': KANO_UK[main], 'answers': n, 'counts': c,
                    'better': round((a + o) / denom, 2), 'worse': round(-(o + m) / denom, 2)})
    order = {'обовʼязкова (Must-be)': 0, 'лінійна (One-dimensional)': 1, 'захоплива (Attractive)': 2}
    out.sort(key=lambda x: (order.get(x['category'], 9), x['worse']))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog='score', description='Пріоритизація за фреймворком.')
    ap.add_argument('framework', choices=list(NEEDS) + ['kano'])
    ap.add_argument('file', help='CSV або JSON; «-» — stdin')
    ap.add_argument('--scale', type=float, default=None, help='шкала importance/satisfaction для opportunity (1, 5 або 10)')
    ap.add_argument('--format', choices=['md', 'json'], default='md')
    ap.add_argument('--capacity', type=float, metavar='N',
                    help='ємність в одиницях зусилля (effort / job_size / duration): провести лінію відсічення')
    ap.add_argument('--version', action='version', version=f'score {__version__}')
    a = ap.parse_args(argv)
    rows = read_rows(a.file)

    if a.framework == 'kano':
        res = kano(rows)
        if a.format == 'json':
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        print('| Фіча | Категорія | Відповідей | Better | Worse |\n|---|---|---|---|---|')
        for r in res:
            print(f"| {r['feature']} | {r['category']} | {r['answers']} | {r['better']} | {r['worse']} |")
        print('\nBetter — наскільки фіча підвищує задоволеність, Worse — наскільки її відсутність його знижує.')
        return 0

    scale = a.scale
    if a.framework == 'opportunity' and scale is None:
        vals = [num(r[k]) for r in rows for k in ('importance', 'satisfaction') if k in r]
        scale = 1.0 if vals and max(vals) <= 1 else 5.0 if vals and max(vals) <= 5 else 10.0
    scored, unscored = score_items(a.framework, rows, scale or 1)
    for it in scored:
        it['warnings'] = it.get('warnings', []) + guardrails(a.framework, it)
    size_key = next((k for k in ('effort', 'job_size', 'duration') if k in NEEDS[a.framework]), None)
    if a.capacity is not None and size_key:
        used = 0.0
        for it in scored:
            v = str(it[size_key])
            m = RANGE.match(v)
            size = max(num(m.group(1)), num(m.group(2))) if m else num(v)    # з запасом: верхній край
            it['fits'] = used + size <= a.capacity
            if it['fits']:
                used += size
        cut = {'capacity': a.capacity, 'used': round(used, 2)}
    else:
        cut = None
    if a.format == 'json':
        print(json.dumps({'framework': a.framework, 'scored': scored, 'unscored': unscored, 'capacity': cut},
                         ensure_ascii=False, indent=2))
        return 0
    has_src = any(it.get('sources') for it in scored)
    print('| # | ID | Задача | Розрахунок | Бал |' + (' Джерела |' if has_src else ''))
    print('|---|---|---|---|---|' + ('---|' if has_src else ''))
    for n, it in enumerate(scored, 1):
        sc = f"{it['score']:g} – {it['score_max']:g}" if 'score_max' in it else f"{it['score']:g}"
        src = ' ' + '; '.join(f'{k}: {v}' for k, v in it.get('sources', {}).items()) + ' |' if has_src else ''
        print(f"| {n} | {it['id']} | {it['title']} | {it['calc']} | {sc} |{src}")
    warn = [(it['id'], w) for it in scored for w in it.get('warnings', [])]
    if warn:
        print('\n**Перевір:**\n')
        for i, w in warn:
            print(f'- {i}: {w}')
    derived = [it['id'] for it in scored if it.get('confidence_from_evidence')]
    if derived:
        print(f"\nВпевненість для {', '.join(derived)} виведено з доказів (Evidence Score Гілада).")
    if cut:
        above = [it['id'] for it in scored if it['fits']]
        below = [it['id'] for it in scored if not it['fits']]
        print(f"\n**Ємність {cut['capacity']:g}:** вміщається {', '.join(above) or '—'} "
              f"({cut['used']:g} з {cut['capacity']:g}, зусилля — за верхнім краєм діапазону). "
              f"Під лінією: {', '.join(below) or '—'}.")
    if any('score_max' in it for it in scored):
        print('\nБал-діапазон — з діапазонів у вхідних даних; сортування за нижнім краєм. '
              'Якщо діапазони задач перетинаються, порядок між ними не визначено.')
    if unscored:
        print('\n**Не оцінено** (числа не вигадуємо — дізнайся відсутнє в того, хто знає):\n')
        for it in unscored:
            print(f"- {it['id']} {it['title']}: бракує {', '.join(it['missing'])}")
    if a.framework == 'opportunity':
        print(f'\nШкала: 0–{scale:g}, нормовано до 0–1. Бал = важливість × (1 − задоволеність).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
