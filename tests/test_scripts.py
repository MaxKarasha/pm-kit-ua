import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, 'examples')
for skill in ('backlog-triage', 'prioritization-frameworks'):
    sys.path.insert(0, os.path.join(ROOT, 'skills', skill, 'scripts'))
import backlog  # noqa: E402
import score  # noqa: E402


def tmp(content, suffix='.csv'):
    f = tempfile.NamedTemporaryFile('w', suffix=suffix, delete=False, encoding='utf-8')
    f.write(content)
    f.close()
    return f.name


class BacklogTest(unittest.TestCase):
    def setUp(self):
        self.items = backlog.load(os.path.join(EX, 'backlog.csv'))

    def groups(self):
        return [{i['id'] for i in g['items']} for g in backlog.cmd_dupes(self.items, 0.3)]

    def test_finds_duplicates_in_other_words_and_language(self):
        gs = self.groups()
        self.assertIn({'CU-104', 'CU-106', 'CU-114'}, gs)      # масове редагування / multi-select / bulk edit
        self.assertIn({'CU-101', 'CU-103'}, gs)                # Excel / CSV
        self.assertIn({'CU-102', 'CU-116'}, gs)                # темна тема / темний режим

    def test_no_false_merge_of_unrelated(self):
        for g in self.groups():
            self.assertNotIn('CU-115', g)                      # оновлення Node.js — не «редагування»
            self.assertNotIn('CU-109', g)

    def test_primary_is_oldest(self):
        g = next(g for g in backlog.cmd_dupes(self.items, 0.3) if g['primary_candidate'] in ('CU-104', 'CU-106', 'CU-114'))
        self.assertEqual(g['primary_candidate'], 'CU-104')
        self.assertEqual(g['reporters'], 3)
        dark = next(g for g in backlog.cmd_dupes(self.items, 0.3) if g['primary_candidate'] == 'CU-102')
        self.assertEqual(dark['votes'], 4)

    def test_aging_and_stats(self):
        today = dt.date(2026, 7, 1)
        old = {r['id'] for r in backlog.cmd_aging(self.items, 180, today)}
        self.assertEqual(old, {'CU-111', 'CU-105', 'CU-102'})
        st = backlog.cmd_stats(self.items, today)
        self.assertEqual(st['total'], 16)
        self.assertIn('CU-111', st['no_reporter'])
        self.assertIn('updated', st['missing_columns'])
        self.assertIn('CU-107', st['impersonal_reporter'])   # моніторинг Sentry
        self.assertIn('CU-110', st['impersonal_reporter'])   # support@
        self.assertNotIn('CU-109', st['impersonal_reporter'])

    def test_clickup_api_json(self):
        p = tmp(json.dumps({'tasks': [
            {'id': 'a1', 'name': 'Темна тема', 'text_content': 'хочемо', 'status': {'status': 'open'},
             'date_created': '1731196800000', 'creator': {'username': 'olena'}},
            {'id': 'a2', 'name': 'Темний режим', 'text_content': 'вночі', 'status': {'status': 'open'},
             'date_created': '1781913600000', 'creator': {'username': 'max'}}], 'last_page': True}), '.json')
        items = backlog.load(p)
        self.assertEqual(items[0]['reporter'], 'olena')
        self.assertEqual(items[0]['status'], 'open')
        self.assertEqual(backlog.parse_date(items[0]['created']), dt.date(2024, 11, 10))
        self.assertEqual(backlog.cmd_dupes(items, 0.3)[0]['primary_candidate'], 'a1')

    def test_column_map(self):
        p = tmp('Номер;Що просять;Хто\n1;Масове редагування;А\n2;Bulk edit;Б\n')
        items = backlog.load(p, 'id=Номер,title=Що просять,reporter=Хто')
        self.assertEqual(items[1]['title'], 'Bulk edit')
        self.assertEqual(len(backlog.cmd_dupes(items, 0.3)), 1)


class ScoreTest(unittest.TestCase):
    def test_rice_ranks_and_refuses_missing(self):
        rows = score.read_rows(os.path.join(EX, 'rice.csv'))
        scored, unscored = score.score_items('rice', rows, 1)
        self.assertEqual([s['id'] for s in scored][:2], ['CU-113', 'CU-112'])
        self.assertEqual(scored[0]['score'], 90)
        self.assertEqual(unscored[0]['id'], 'CU-102')
        self.assertEqual(unscored[0]['missing'], ['reach'])

    def test_confidence_formats(self):
        for c in ('80%', '80', '0.8', '0,8'):
            self.assertAlmostEqual(score.num(c, pct=True), 0.8)

    def test_ukrainian_columns_and_ice(self):
        p = tmp('назва,вплив,впевненість,легкість\nА,8,7,5\nБ,9,3,9\n')
        scored, _ = score.score_items('ice', score.read_rows(p), 1)
        self.assertEqual(scored[0]['title'], 'А')
        self.assertEqual(scored[0]['score'], 280)

    def test_opportunity_scale(self):
        rows = score.read_rows(os.path.join(EX, 'opportunity.csv'))
        scored, _ = score.score_items('opportunity', rows, 5)
        self.assertEqual(scored[0]['id'], 'N2')
        self.assertAlmostEqual(scored[0]['score'], 0.84 * 0.7, places=3)

    def test_wsjf_and_cd3(self):
        p = tmp('id,value,time_criticality,risk_reduction,job_size,cost_of_delay,duration\nA,8,13,3,8,1000,2\nB,5,2,1,2,300,0\n')
        scored, _ = score.score_items('wsjf', score.read_rows(p), 1)
        self.assertEqual(scored[0]['id'], 'B')          # (5+2+1)/2 = 4 > (8+13+3)/8 = 3
        scored, unscored = score.score_items('cd3', score.read_rows(p), 1)
        self.assertEqual(scored[0]['score'], 500)
        self.assertEqual(unscored[0]['id'], 'B')         # тривалість 0 — некоректно, не вигадуємо

    def test_kano(self):
        res = {r['feature']: r['category'] for r in score.kano(score.read_rows(os.path.join(EX, 'kano.csv')))}
        self.assertTrue(res['2FA'].startswith('обовʼязкова'))
        self.assertTrue(res['Темна тема'].startswith('захоплива'))
        self.assertTrue(res['Дашборд урожайності'].startswith('лінійна'))

    def test_ranges_and_sources(self):
        p = tmp('id,title,reach,impact,confidence,effort,reach_source\nA,X,3,1,80%,1-3,3 заявники\nB,Y,1-7,1-2,50%,3-6,\n')
        scored, unscored = score.score_items('rice', score.read_rows(p), 1)
        a = next(x for x in scored if x['id'] == 'A')
        self.assertAlmostEqual(a['score'], 0.8)          # гірший край: зусилля 3
        self.assertAlmostEqual(a['score_max'], 2.4)      # кращий край: зусилля 1
        self.assertEqual(a['sources'], {'reach_source': '3 заявники'})
        self.assertFalse(unscored)

    def test_cli(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'skills', 'prioritization-frameworks', 'scripts', 'score.py'),
                            'rice', os.path.join(EX, 'rice.csv')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0)
        self.assertIn('Не оцінено', r.stdout)


if __name__ == '__main__':
    unittest.main()
