"""공공 소각장과 매립장 자료를 시군이 적은 '그대로 묻은 양'과 맞춰 보고 data/facility.json에 적는다.

    python fetch.py, python build.py 다음에 python facility.py
"""
import concurrent.futures as cf
import io
import json
import re
import warnings
import zipfile
from collections import defaultdict
from pathlib import Path

import build

HERE = Path(__file__).parent
FULL = .8  # 하루 48톤 이상 소각장 가운데 위쪽 4분의 1이 2025년에 해낸 만큼(시설용량 x 365일의 80%)

# 2026년 5월 정부가 지방재정투자심사를 면제하기로 한 소각시설 20곳 가운데 수도권 밖 15곳(이투데이 2026-05-22)
FAST = ['세종 세종시', '충북 충주시', '충북 영동군', '충남 아산시', '전북 전주시', '전남 담양군', '전남 고흥군', '전남 영암군', '전남 장성군', '전남 완도군',
        '대구', '경북 김천시', '경북 고령군', '경남 창녕군', '강원 철원군']


def num(x):
    try:
        return float(re.sub(r'[^\d.\-]', '', str(x if x is not None else '')) or 0)
    except ValueError:
        return 0.


def table(rows, want):
    """시설 한 줄씩 (시도, 시군구, 시설 이름, {열 이름: 값}). want는 {이름: 머리글에 든 말}. 같은 머리글의 다음 칸은 (말, 몇 칸 뒤)로 적는다.
    모든 칸이 똑같은 줄이 두 번 나오면 하나로 센다(2025년 청도군 매립시설)"""
    rows = [list(r) for r in rows if any(c is not None for c in r)]
    h = next(i for i, r in enumerate(rows) if r[0] == '연번')
    clean = [re.sub(r'\s', '', str(c or '')) for c in rows[h]]
    at = {k: next(i for i, c in enumerate(clean) if w in c) + d for k, (w, d) in want.items()}
    sido, gu, out, seen = '', '', [], set()
    for r in rows[h + 1:]:
        if r[1]:
            sido, gu = str(r[1]).strip(), ''
        gu = str(r[2] or gu).strip()
        if sido and r[3] and gu not in ('합계', '소계'):
            key = (sido, gu, *map(str, r[3:]))
            if key in seen:
                continue
            seen.add(key)
            out.append((sido, gu, str(r[3]).strip(), {k: num(r[i]) for k, i in at.items()}))
    return out


BURN = {'cap': ('시설용량', 0), 'ton': ('처리량', 0)}
BURY = {'left': ('잔여매립', 0), 'm3': ('년매립량', 0), 'ton': ('년매립량', 1)}


def load(year):
    import openpyxl
    warnings.simplefilter('ignore')
    z = zipfile.ZipFile(HERE / f'work/{year}.zip')
    name = next(n for n in z.namelist() if re.match(r'02_06_\d{4}', n.split('/')[-1]))
    book = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True, data_only=True)
    sheet = lambda w: next(s for s in book if '공공' in s.title and w in s.title).iter_rows(values_only=True)
    return table(sheet('소각'), BURN), table(sheet('매립'), BURY)


def spare(burners, full=FULL):
    """소각장마다 full까지 더 태울 수 있는 양을 더한다. 2025년에 멈춰 있던 곳과 하수 찌꺼기만 태우는 곳은 뺀다"""
    return sum(max(0, v['cap'] * 365 * full - v['ton']) for _, _, n, v in burners if v['ton'] > 0 and '슬러지' not in n)


if __name__ == '__main__':
    with cf.ProcessPoolExecutor(2) as ex:
        got = dict(zip(build.YEARS, ex.map(load, build.YEARS)))
        home = build.places(ex.submit(build.load, build.YEARS[-1]).result()[0])
    last = build.YEARS[-1]
    burn, bury = got[last]
    big = sorted(v['ton'] / v['cap'] / 365 for _, _, _, v in burn if v['cap'] >= 48)
    out = {'top_quarter': round(big[int(len(big) * .75)], 3),
           'landfill_ton': {y: round(sum(v['ton'] for s, _, _, v in got[y][1] if s not in build.CAPITAL)) for y in build.YEARS},
           'count': [len(burn), len(bury)], 'fast': FAST, 'sido': [], 'places': {}}
    for s in sorted({k[0] for k in home if k[0] not in build.CAPITAL}):
        b = [x for x in burn if x[0] == s]
        out['sido'].append([s, round(sum(v[3] for k, v in home.items() if k[0] == s)), round(sum(v[5] for k, v in home.items() if k[0] == s)), round(spare(b)), round(spare(b, .9))])
    years = {y: defaultdict(float) for y in build.YEARS}
    for y in build.YEARS:
        for s, g, _, v in got[y][1]:
            years[y][s, g] += v['ton']
    for k in home:
        if k[0] in build.CAPITAL:
            continue
        b, l = [x[3] for x in burn if x[:2] == k], [x[3] for x in bury if x[:2] == k]
        if b or l:
            out['places'][' '.join(k)] = {'burn': [len([1 for v in b if v['ton'] > 0]), round(sum(v['cap'] for v in b if v['ton'] > 0), 1), round(sum(v['ton'] for v in b))],
                                          'fill': [round(years[y][k]) for y in build.YEARS]}
    (HERE / 'data/facility.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print({k: v for k, v in out.items() if k != 'places'}, len(out['places']))
    print([sum(r[i] for r in out['sido']) for i in (1, 2, 3, 4)])
