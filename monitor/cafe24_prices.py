"""카페24 기반 공식몰(씰리·베스트슬립) 매트리스 가격 스냅샷 수집기.

카테고리 목록의 상품을 모두 열어 사이즈 옵션별 판매가(기본가 + 옵션 추가금)를 기록한다.
사용: python3 cafe24_prices.py <브랜드> out.json
"""
import json, re, sys, time, html, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
UA = {"User-Agent": "Mozilla/5.0", "Accept-Language": "ko-KR"}
SITES = {
    "씰리": {"base": "https://sealy.co.kr", "lists": ["/category/매트리스/391/", "/category/슈퍼싱글ss/392/", "/category/퀸q/394/", "/category/킹ki/395/", "/category/칼킹ck/396/", "/category/레귤러킹rk/397/"], "detail": "/product/x/{no}/"},
    "베스트슬립": {"base": "https://bestsleep.us", "lists": ["/product/list.html?cate_no=236"], "detail": "/product/detail.html?product_no={no}&cate_no=236"},
}
SIZE_WORDS = [("라지킹", "라지킹"), ("레귤러킹", "라지킹"), ("RK", "라지킹"), ("CK", "라지킹"), ("킹", "킹"), ("KI", "킹"), ("K", "킹"),
              ("퀸", "퀸"), ("Q", "퀸"), ("더블", "더블"), ("D", "더블"), ("슈퍼싱글", "슈퍼싱글"), ("SS", "슈퍼싱글"), ("싱글", "싱글"), ("S", "싱글")]


def get(url):
    url = urllib.parse.quote(url, safe=":/?=&%")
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


def size_of(text):
    t = text.upper()
    for w, s in SIZE_WORDS:
        if len(w) <= 2:
            if re.search(r"(^|[^A-Z])" + w + r"($|[^A-Z])", t):
                return s
        elif w in text:
            return s
    return ""


def products(site):
    nos = []
    for lst in site["lists"]:
        page = 1
        while page < 30:
            sep = "&" if "?" in lst else "?"
            s = get(site["base"] + lst + f"{sep}page={page}")
            found = [n for n in re.findall(r"product_no=(\d+)|/product/[^\"'/]+/(\d+)/", s) for n in n if n]
            new = [n for n in dict.fromkeys(found) if n not in nos]
            if not new:
                break
            nos += new
            page += 1
    return nos


def detail(site, no):
    url = site["base"] + site["detail"].format(no=no)
    s = get(url)
    name = re.search(r"var product_name = '([^']*)'", s)
    price = re.search(r"var product_price = '(\d+)'", s)
    if not name or not price:
        return []
    name = html.unescape(name.group(1))
    if re.search(r"케어|커버|패드|토퍼|베개|프레임|헤드보드", name) and "매트리스" not in name:
        return []
    base = int(price.group(1))
    custom = re.search(r"소비자가\s*:?\s*(?:<[^>]+>\s*)*([\d,]+)", s)
    custom = num(custom.group(1)) if custom else None
    opts, best = [], -1
    for sel in re.findall(r'<select[^>]*id="product_option_id\d"[^>]*>(.*?)</select>', s, re.S):
        o = [(v, html.unescape(t).strip()) for v, t in re.findall(r'<option value="([^"]*)"[^>]*>([^<]+)</option>', sel) if v and not v.startswith("*")]
        score = sum(1 for _, t in o if size_of(re.sub(r"\([+-][\d,]+원\)", "", t)))
        if score > best:
            opts, best = o, score
    model = re.sub(r"^\[[^\]]*\]\s*", "", name).strip()
    rows = []
    if not opts or len(opts) == 1:
        sz = size_of(opts[0][1] if opts else name)
        rows.append({"모델": re.sub(r"\s+(RK|CK|KI|K|Q|D|SS|S)$", "", model), "사이즈": sz, "옵션": opts[0][1] if opts else "",
                     "판매가": base, "정가": custom})
    else:
        for v, t in opts:
            add = re.search(r"\(([+-])\s*([\d,]+)원\)", t)
            delta = (1 if not add or add.group(1) == "+" else -1) * (num(add.group(2)) if add else 0)
            label = re.sub(r"\s*\([+-][\d,]+원\)", "", t)
            rows.append({"모델": model, "사이즈": size_of(label), "옵션": label, "판매가": base + delta, "정가": None})
    rows = [r for r in rows if r["판매가"]]
    for r in rows:
        r.update({"상품번호": f"{no}:{r['옵션']}", "상품명": name, "링크": url})
    return rows


def main(brand, path):
    site = SITES[brand]
    try:
        d = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        d = {"rows": []}
    today = NOW.strftime("%Y-%m-%d")
    nos, rows, errors = products(site), [], []
    for no in nos:
        try:
            for r in detail(site, no):
                r.update({"브랜드": brand, "조사일": today, "조사시각": NOW.strftime("%Y-%m-%d %H:%M")})
                rows.append(r)
        except Exception as e:
            errors.append(f"{no}: {type(e).__name__}")
    d["rows"] = [r for r in d["rows"] if not (r["조사일"] == today and r.get("브랜드") == brand)] + rows
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{brand} products={len(nos)} rows={len(rows)} errors={len(errors)}")


if __name__ == "__main__":
    import urllib.parse
    main(sys.argv[1], sys.argv[2])
