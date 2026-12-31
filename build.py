"""시군구마다 종량제봉투처럼 섞어 버린 생활쓰레기를 얼마나 그대로 묻는지 모아 data/result.json에 적는다.

    python fetch.py 로 받은 뒤 python build.py
"""
import io
import json
import re
import warnings
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
YEARS = [2023, 2024, 2025]  # 2022년 자료는 표의 모양과 나누는 방법이 달라 쓰지 않는다
CAPITAL = ('서울', '인천', '경기')


def number(x):
    return x if isinstance(x, (int, float)) else float(re.sub(r'[^\d.]', '', str(x or '')) or 0)


def mixed(rows):
    """{(시도, 시군구): [낸 양, 재활용, 소각, 매립, 기타, 매립 가운데 탈 수 있는 것]}. '혼합배출' 묶음만 읽는다. 단위는 톤"""
    rows = list(rows)
    head = next(i for i, r in enumerate(rows) if r[0] == '시도')
    at = next(i for i, c in enumerate(rows[head]) if '발생량' in str(c or ''))
    assert rows[head][at + 1] == '총계' and [str(rows[head + 1][at + k]) for k in (1, 4, 5, 6)] == ['재활용', '소각', '매립', '기타'], rows[head + 1]
    out, sido, gu, group = {}, '', '', ''
    for r in rows[head + 3:]:
        sido, gu = str(r[0] or sido).strip(), str(r[1] or gu).strip()
        group = str(r[2] or group)
        if '혼합배출' in group and str(r[3] or '').strip() == '가연성':
            out[sido, gu].append(number(r[at + 5]))
        if '혼합배출' in str(r[2] or '') and '소계' in str(r[3] or ''):
            assert (sido, gu) not in out, (sido, gu)
            out[sido, gu] = [number(r[at + k]) for k in (0, 1, 4, 5, 6)]
    return out


def load(year):
    import openpyxl
    warnings.simplefilter('ignore')
    z = zipfile.ZipFile(HERE / f'work/{year}.zip')
    name = next(n for n in z.namelist() if re.match(r'02_01_\d{4}', n.split('/')[-1]))
    book = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True, data_only=True)
    sheet = lambda *w: mixed(next(s for s in book if '시군구' in s.title and all(x in s.title for x in w)).iter_rows(values_only=True))
    s = next(s for s in book if '시군구' in s.title and '관리구역' in s.title)
    people, sido = {}, ''
    for r in s.iter_rows(values_only=True):
        sido = str(r[0] or sido).strip()
        people[sido, str(r[1] or '').strip()] = number(r[3])
    return sheet('(가정)'), sheet('배출시설계'), people


def places(t):
    return {k: v for k, v in t.items() if k[0] != '전국' and k[1] not in ('합계', '소계')}


def outside(k):
    return k[0] not in CAPITAL


if __name__ == '__main__':
    import concurrent.futures as cf
    with cf.ProcessPoolExecutor(2) as ex:
        got = dict(zip(YEARS, ex.map(load, YEARS)))
    home = {y: places(got[y][0]) for y in YEARS}
    biz = {y: places(got[y][1]) for y in YEARS}
    total = lambda t, f, i: round(sum(v[i] for k, v in t.items() if f(k)))
    inside = lambda k: not outside(k)
    now, people = home[YEARS[-1]], got[YEARS[-1]][2]
    out = {'years': YEARS,
           'nation': {y: [round(x) for x in got[y][0]['전국', '합계']] for y in YEARS},
           'outside': {y: [total(home[y], outside, i) for i in (0, 2, 3, 5)] for y in YEARS},  # 낸 양, 소각, 매립, 매립 가운데 탈 수 있는 것
           'capital': {y: [total(home[y], inside, i) for i in (0, 2, 3, 5)] for y in YEARS},
           'business': {y: [total(biz[y], outside, 3), total(biz[y], inside, 3)] for y in YEARS},
           'places': sorted(([*k, round(v[0]), round(v[2]), [round(home[y][k][3]) if k in home[y] else None for y in YEARS], round(people[k])] for k, v in now.items() if outside(k)), key=lambda p: -p[4][-1])}
    (HERE / 'data/result.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print({k: v for k, v in out.items() if k != 'places'}, len(out['places']), out['places'][:3])
