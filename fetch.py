"""자원순환정보시스템에서 '전국 폐기물 발생 및 처리현황' 결과표를 work/에 받는다. 누리집의 붙임 파일 링크와 같고 가입이 필요 없다."""
import concurrent.futures as cf
import re
import urllib.request
from pathlib import Path

WORK = Path(__file__).parent / 'work'
SITE = 'https://www.recycling-info.or.kr'
POSTS = {2025: 1680, 2024: 1596, 2023: 1512, 2022: 1416, 2021: 1296, 2020: 1200}


def job(item):
    year, post = item
    page = f'{SITE}/rrs/stat/envStatDetail.do?bbsId=BBSMSTR_000000000002&nttId={post}&s_nttSj=KEC005'
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0', 'Referer': page}), timeout=90).read()
    files = re.findall(r'href="(/cmm/fms/FileDownload\.do[^"]+)"[^>]*>\s*(.*?)&nbsp;', get(page).decode('utf-8', 'ignore'), re.S)
    out = []
    for link, name in files:
        if name.endswith(('.zip', '.xlsx')):
            data = get(SITE + link.replace('&amp;', '&'))
            (WORK / f'{year}{name[-5:] if name.endswith("xlsx") else ".zip"}').write_bytes(data)
            out.append((name, len(data), data[:2]))
    return year, [n for _, n in files], out


if __name__ == '__main__':
    WORK.mkdir(exist_ok=True)
    with cf.ThreadPoolExecutor(3) as ex:
        for r in ex.map(job, POSTS.items()):
            print(*r, sep='\n  ')
