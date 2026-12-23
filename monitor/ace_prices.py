"""에이스침대몰 가격 스냅샷 수집기.

매트리스 카테고리(전체·사이즈별)에 걸린 상품을 모두 열어 판매가·할인가를 기록한다.
기존 기록(JSON)에 오늘 스냅샷을 더한다. 같은 날 다시 돌리면 오늘 것만 바꾼다.
사용: python3 ace_prices.py ace_prices.json
"""
import json, re, sys, time, html, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
BASE = "https://www.acebedmall.co.kr"
UA = {"User-Agent": "Mozilla/5.0", "Accept-Language": "ko-KR"}
CATS = {"2": "매트리스", "81": "라지킹", "39": "킹", "38": "퀸", "37": "더블", "36": "슈퍼싱글/디럭스"}
# 카테고리 목록에 안 걸리지만 원고·비교표에 쓴 상품
EXTRA = ["G1708171029_1451"]  # HYBRID TECH BLUE 퀸
SIZES = ["라지킹", "킹", "퀸", "더블", "슈퍼싱글", "디럭스", "싱글"]


def get(url):
    for wait in (0, 10, 30):
        time.sleep(wait or 0.8)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if wait == 30:
                raise


def num(s):
    s = re.sub(r"[^0-9]", "", s or "")
    return int(s) if s else None


def detail(gno):
    page = get(f"{BASE}/front/goods/goodsDetail.do?goodsNo={gno}")
    name = re.search(r"nameDesc = '([^']*)'", page)
    name = html.unescape(name.group(1)) if name else ""
    block = re.search(r'class="order-info">(.*?)</dl>\s*<dl>\s*</dl>', page, re.S)
    b = block.group(1) if block else page[:0]
    list_p = re.search(r'class="prev-price">\s*([\d,]+)', b)
    sale = re.search(r'class="blue-txt txt-18">\s*<span>\s*(\d+)%</span>\s*([\d,]+)', b)
    only = re.search(r"<dt>판매가</dt>\s*<dd[^>]*>\s*(?:<[^>]+>\s*)*([\d,]+)", b)
    lp = num(list_p.group(1)) if list_p else (num(only.group(1)) if only else None)
    sp = num(sale.group(2)) if sale else lp
    rate = int(sale.group(1)) if sale else 0
    size = next((s for s in SIZES if s in name), "")
    kind = "매트리스" if "매트리스" in name else ("침대" if re.search("침대|프레임", name) else "기타")
    build = "투매트리스" if "투매트리스" in name else ("원매트리스" if "원매트리스" in name else "")
    clean = re.sub(r"^\(\d+%\s*할인\)\s*", "", name)
    model = re.sub(r"\s*(" + "|".join(SIZES) + r")\s*", " ", clean).replace("원매트리스", "").replace("투매트리스", "")
    model = re.sub(r"\s+", " ", model).strip().replace("하이브리드 테크7", "하이브리드 테크 7")
    return {"상품번호": gno, "상품명": name, "모델": model, "사이즈": size, "구성": build, "품목": kind,
            "판매가": lp, "할인가": sp, "할인율": rate, "링크": f"{BASE}/front/goods/goodsDetail.do?goodsNo={gno}"}


def main(path):
    try:
        d = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        d = {"rows": []}
    today = NOW.strftime("%Y-%m-%d")
    ids = []
    for c in CATS:
        page = get(f"{BASE}/front/search/categorySearch.do?searchYn=N&ctgNo={c}")
        for g in re.findall(r"goodsNo=(G[0-9_]+)", page):
            if g not in ids:
                ids.append(g)
    ids += [g for g in EXTRA if g not in ids]
    rows, errors = [], []
    for g in ids:
        try:
            r = detail(g)
            if r["판매가"] and r["품목"] == "매트리스":
                r["조사일"] = today
                r["조사시각"] = NOW.strftime("%Y-%m-%d %H:%M")
                rows.append(r)
        except Exception as e:
            errors.append(f"{g}: {type(e).__name__}")
    d["rows"] = [r for r in d["rows"] if r["조사일"] != today] + rows
    d["rows"].sort(key=lambda r: (r["조사일"], r["모델"], r["사이즈"], r.get("구성", "")))
    d["meta"] = [
        {"label": "마지막 수집", "value": NOW.strftime("%Y-%m-%d %H:%M KST")},
        {"label": "오늘 수집한 매트리스 상품", "value": str(len(rows))},
        {"label": "수집 실패", "value": "; ".join(errors) or "없음"},
        {"label": "ace_prices.py", "value": open(__file__, encoding="utf-8").read(), "type": "code", "lang": "python"},
    ]
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"ids={len(ids)} mattresses={len(rows)} errors={len(errors)}")


if __name__ == "__main__":
    main(sys.argv[1])
