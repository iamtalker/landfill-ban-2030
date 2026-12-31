import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import build

D = json.loads((ROOT / 'data/result.json').read_text(encoding='utf-8'))
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')
README = (ROOT / 'README.md').read_text(encoding='utf-8')
P = D['places']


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


if __name__ == '__main__':
    unittest.main()
