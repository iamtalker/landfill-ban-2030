import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import build
import facility
import how

D = json.loads((ROOT / 'data/result.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')
README = (ROOT / 'README.md').read_text(encoding='utf-8')
P = D['places']
F = json.loads((ROOT / 'data/facility.json').read_text(encoding='utf-8'))


class Data(unittest.TestCase):
    def test_places_add_up_to_nation(self):
        for y in map(str, D['years']):
            for i, j in ((0, 0), (1, 2), (2, 3), (3, 5)):
                self.assertAlmostEqual(D['outside'][y][i] + D['capital'][y][i], D['nation'][y][j], delta=60)
        for i in range(3):
            self.assertAlmostEqual(sum(p[4][i] or 0 for p in P), D['outside'][str(D['years'][i])][2], delta=100)

    def test_each_place_is_possible(self):
        self.assertEqual(len({(p[0], p[1]) for p in P}), len(P))
        for s, g, made, burn, bury, people in P:
            self.assertLessEqual(burn + bury[-1], made + 2, (s, g))
            self.assertGreater(people, 5000, (s, g))
            self.assertNotIn(s, build.CAPITAL)

    def test_reader(self):
        head = [['시도', '시군구', '폐기물 종류', '', '', '2025년 발생량', '총계'] + [''] * 5, [''] * 6 + ['재활용', '', '', '소각', '매립', '기타'], [''] * 12]
        body = [['경남', '가군', '합계', '', '', 9, 0, 0, 0, 0, 9, 0], ['', '', '종량제방식 등 혼합배출', '소계', '', '1,000.5', 100, 0, 0, 300, 600.5, 0],
                ['', '', '', '가연성', '소계', 700, 0, 0, 0, 300, 400, 0], ['', '', '재활용', '소계', '', 5, 5, 0, 0, 0, 0, 0], ['', '', '', '가연성', '', 5, 5, 0, 0, 0, 7, 0]]
        self.assertEqual(build.mixed(head + body), {('경남', '가군'): [1000.5, 100, 300, 600.5, 0, 400]})


class Words(unittest.TestCase):
    def test_numbers(self):
        a, b = D['outside']['2023'], D['outside']['2025']
        share = [p[4][-1] / p[2] for p in P]
        man = lambda x: f'{x / 1e4:.0f}만 톤'
        for text in (PAGE, README):
            for s in (man(a[0]), man(a[1]), man(a[2]), man(b[0]), man(b[1]), man(b[2]), f'{1 - b[2] / a[2]:.0%}', f'{b[3] / b[2]:.0%}', f'{sum(p[4][-1] for p in P[:10]) / b[2]:.0%}',
                      f'{sum(x >= .5 for x in share)}곳', f'{sum(x < .01 for x in share)}곳'):
                self.assertIn(s, text)
        self.assertLess(abs(b[0] / a[0] - 1), .03)  # 버린 양은 거의 그대로
        self.assertGreater(b[1] - a[1], .7 * (a[2] - b[2]))  # 묻은 양이 준 만큼 태운 양이 늘었다
        more = sum(p[4][0] is not None and p[4][2] > p[4][0] * 1.1 and p[4][2] - p[4][0] > 500 for p in P)
        self.assertIn(f'<li>{more}곳은 2023년보다', PAGE)
        self.assertFalse(re.search(r'\{[a-z0-9]+\}', PAGE.split('<script>')[0].split('</style>')[1]))


class Facility(unittest.TestCase):
    def test_table(self):
        rows = [['연번', '시도', '시군구', '시설명', '시설용량', '2025년\n처리량'], [None] * 6, ['2개소', '전국', '합계', None, 30, 9], ['2개소', '경남', '소계', None, 30, 9],
                [1, None, '가군', '하나', '10', '1,000.5'], [2, None, None, '하나', '10', '1,000.5'], [2, None, None, '둘', 20, None]]
        got = facility.table(rows, facility.BURN)
        self.assertEqual(got, [('경남', '가군', '하나', {'cap': 10, 'ton': 1000.5}), ('경남', '가군', '둘', {'cap': 20, 'ton': 0})])
        self.assertAlmostEqual(facility.spare(got), 10 * 365 * .8 - 1000.5)  # 멈춘 곳은 빼고
        self.assertEqual(facility.spare([('울산', '남구', '슬러지 시설', {'cap': 10, 'ton': 1})]), 0)

    def test_matches_places(self):
        self.assertAlmostEqual(sum(r[1] for r in F['sido']), D['outside']['2025'][2], delta=20)
        self.assertAlmostEqual(sum(r[2] for r in F['sido']), D['outside']['2025'][3], delta=20)
        self.assertLessEqual(set(F['places']), {f'{p[0]} {p[1]}' for p in P})

    def test_words(self):
        fire, low, high = (sum(r[i] for r in F['sido']) for i in (2, 3, 4))
        a, b = F['landfill_ton']['2023'], F['landfill_ton']['2025']
        for text in (PAGE, README):
            for s in (f'{fire / 1e4:.0f}만 톤', f'{low / 1e4:.0f}만 톤', f'{a / 1e4:.0f}만 톤', f'{b / 1e4:.0f}만 톤', f'{1 - b / a:.0%} 줄', f"{F['places']['전남 여수시']['fill'][2] / 1e4:.1f}만 톤"):
                self.assertIn(s, text)
        self.assertIn(f'{high / 1e4:.0f}만 톤', PAGE)
        self.assertEqual({r[0] for r in F['sido'] if r[4] < r[2]}, {'대구', '광주', '대전', '전남'})
        new = (360 + 150 + 200) * 365 * facility.FULL
        self.assertIn(f'한 해 {new / 1e4:.1f}만 톤입니다', PAGE)
        self.assertTrue(1 < (low + new) / fire < 1.1)
        daegu = next(r for r in F['sido'] if r[0] == '대구')
        self.assertIn(f'{360 * 365 * facility.FULL / 1e4:.1f}만 톤이라 모자라던 {(daegu[2] - daegu[3]) / 1e4:.1f}만 톤보다', PAGE)
        fast = sum(p[4][2] for p in P if f'{p[0]} {p[1]}' in F['fast'])
        whole = D['outside']['2025'][2]
        self.assertEqual(sum(f'{p[0]} {p[1]}' in F['fast'] for p in P), len(F['fast']) - 1)  # 대구는 시 전체
        self.assertIn(f'모두 {fast / 1e4:.1f}만 톤으로 전체의 {fast / whole:.0%}입니다. 대구까지 더해도 {(fast + daegu[1]) / whole:.0%}입니다', PAGE)
        three = sum(p[4][2] for p in P if p[0] == '경남' and p[1] in ('진주시', '사천시', '양산시'))
        self.assertIn(f'세 곳은 2025년에 {three / 1e4:.1f}만 톤을 묻었습니다', PAGE)
        gn = next(r for r in F['sido'] if r[0] == '경남')
        for text in (PAGE, README):
            self.assertRegex(text, f'{gn[3] / 1e4:.1f}만 톤[^.]*[^0-9.]{gn[2] / 1e4:.1f}만 톤')
        self.assertIn(f'한 해 {150 * 365 * facility.FULL / 1e4:.1f}만 톤이 더해집니다', PAGE)
        self.assertGreater(gn[3] + 150 * 365 * facility.FULL, gn[2] * 1.5)
        self.assertFalse({f'{p[0]} {p[1]}' for p in P if p[1] in ('진주시', '창원시', '천안시', '광양시', '경산시')} & set(F['fast']))
        self.assertEqual(round((D['outside']['2024'][2] + D['business']['2024'][0]) / 1e4), 126)
        self.assertAlmostEqual(F['top_quarter'], facility.FULL, delta=.01)
        drop = min(P, key=lambda p: p[4][2] - (p[4][0] or 0))
        self.assertEqual(drop[:2] + [drop[4][2]], ['전남', '여수시', 0])


class How(unittest.TestCase):
    def test_ways(self):
        blank = [None] * 4
        head = [['시도', '시군구', '폐기물 종류', None, None, '2025년 발생량', '총계', *[None] * 5, '공공처리', *[None] * 5, '자가처리', *[None] * 5, '위탁처리', *[None] * 5], blank, blank]
        row = ['경남', '가군', '종량제방식 등 혼합배출', '소계', None, 100, 5, 0, 0, 90, 4, 1, 0, 0, 0, 20, 4, 0, 0, 0, 0, 0, 0, 0, 5, 0, 0, 70, 0, 1]
        got = how.ways(head + [row])
        self.assertEqual(got, {('경남', '가군'): [100, 4, 20, 70, 5, 1]})
        self.assertEqual(how.main_way(got['경남', '가군']), '맡겨 태움')
        self.assertEqual(how.main_way([100, 0, 50, 50, 0, 0]), '섞어 씀')

    def test_words(self):
        H = json.loads((ROOT / 'data/how.json').read_text(encoding='utf-8'))
        self.assertEqual(set(H), {f'{p[0]} {p[1]}' for p in P if p[4][-1] / p[2] < .01})
        n = lambda w: list(H.values()).count(w)
        self.assertIn(f"{len(H)}곳 가운데 {n('공공 소각장')}곳은 공공 소각장에서, {n('맡겨 태움')}곳은 맡겨서 태우고, {n('재활용이나 연료로')}곳은 재활용하거나 연료로 만들고, {n('섞어 씀')}곳은", PAGE)
        self.assertEqual((H['전북 부안군'], H['경남 남해군']), ('맡겨 태움', '공공 소각장'))
        for p in P:
            if p[1] in ('부안군', '남해군'):
                self.assertGreater(p[4][0], 5000)
                self.assertEqual(p[4][2], 0)


if __name__ == '__main__':
    unittest.main()
