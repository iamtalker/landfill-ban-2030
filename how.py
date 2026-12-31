"""거의 묻지 않는 시군(1% 미만)이 섞어 버린 쓰레기를 어떻게 처리하는지 나누어 data/how.json에 적는다. fetch.py 다음에 돌린다."""
import io
import json
import re
import warnings
import zipfile
from collections import Counter
from pathlib import Path

import build

HERE = Path(__file__).parent
NAMES = ['공공 소각장', '맡겨 태움', '재활용이나 연료로', '기타']


def ways(rows):
    """{(시도, 시군구): [낸 양, 매립, 공공 소각, 위탁 소각, 재활용, 기타]}. 총계, 공공, 자가, 위탁이 여섯 칸씩 이어진다"""
    rows = list(rows)
    head = next(i for i, r in enumerate(rows) if r[0] == '시도')
    at = next(i for i, c in enumerate(rows[head]) if '발생량' in str(c or ''))
    assert [rows[head][at + k] for k in (1, 7, 13, 19)] == ['총계', '공공처리', '자가처리', '위탁처리'], rows[head]
    out, sido, gu = {}, '', ''
    for r in rows[head + 3:]:
        sido, gu = str(r[0] or sido).strip(), str(r[1] or gu).strip()
        if '혼합배출' in str(r[2] or '') and '소계' in str(r[3] or ''):
            out[sido, gu] = [build.number(r[at + k]) for k in (0, 5, 10, 22, 1, 6)]
    return out


def main_way(v):
    """60% 넘게 한 가지로 처리하면 그 이름, 아니면 '섞어 씀'"""
    k = max(range(4), key=lambda i: v[2 + i])
    return NAMES[k] if v[2 + k] >= .6 * v[0] else '섞어 씀'


if __name__ == '__main__':
    import openpyxl
    warnings.simplefilter('ignore')
    z = zipfile.ZipFile(HERE / f'work/{build.YEARS[-1]}.zip')
    name = next(n for n in z.namelist() if re.match(r'02_01_\d{4}', n.split('/')[-1]))
    book = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True, data_only=True)
    t = build.places(ways(next(s for s in book if '시군구' in s.title and '(가정)' in s.title).iter_rows(values_only=True)))
    low = {' '.join(k): main_way(v) for k, v in t.items() if build.outside(k) and v[1] < .01 * v[0]}
    (HERE / 'data/how.json').write_text(json.dumps(low, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(len(low), Counter(low.values()))
