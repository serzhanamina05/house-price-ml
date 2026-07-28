# parse_cards.py — Krisha detail → CSV (чистые поля, устойчивый парсер)
# Требует: requests, beautifulsoup4, lxml, pandas
# links.csv: listing_id,url
# запуск:  python parse_cards.py --input links.csv --out krisha_raw.csv --rate-min 5 --rate-max 10

import argparse, csv, json, random, re, time
from typing import Optional, Tuple
import pandas as pd, requests
from bs4 import BeautifulSoup

# ---------------- HTTP ----------------
UA_POOL = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36",
]
SESSION = requests.Session()
BLOCK_RE = re.compile(r"(captcha|Проверка безопасности|cloudflare|ddos)", re.I)

def get_html(url: str, retries: int = 4) -> Optional[str]:
    for i in range(retries):
        HEAD = {
            "User-Agent": random.choice(UA_POOL),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ru-RU,ru;q=0.9",
            "Referer": "https://krisha.kz/",
            "Connection": "keep-alive",
        }
        try:
            r = SESSION.get(url, headers=HEAD, timeout=40)
            if r.status_code == 200 and not BLOCK_RE.search(r.text):
                return r.text
        except Exception:
            pass
        time.sleep(8 * (i + 1))
    return None

# ---------------- helpers ----------------
DIG = re.compile(r"[^\d]")

def t(el) -> str:
    return el.get_text(" ", strip=True).replace("\xa0", " ").strip() if el else ""

def soupify(html: str) -> BeautifulSoup:
    try:
        return BeautifulSoup(html, "lxml")
    except Exception:
        return BeautifulSoup(html, "html.parser")

def only_int(s: Optional[str]) -> Optional[int]:
    if not s: return None
    s = DIG.sub("", s)
    return int(s) if s else None

def ffloat(s: Optional[str]) -> Optional[float]:
    if not s: return None
    try: return float(re.sub(r"[^0-9.,]", "", s).replace(",", "."))
    except Exception: return None

def extract_floor_pair(blob: str) -> Tuple[Optional[int], Optional[int], Optional[str]]:
    b = (blob or "").lower()
    m = re.search(r"(\d+)\s*(?:из|/)\s*(\d+)", b)
    if m:
        fn, ft = int(m.group(1)), int(m.group(2))
        return fn, ft, f"{fn}/{ft} этаж"
    m = re.search(r"(?:этаж\D*|^|\s)(\d{1,2})(?:\D|$)", b)
    if m:
        fn = int(m.group(1)); return fn, None, f"{fn} этаж"
    return None, None, None

def json_ld(soup: BeautifulSoup) -> dict:
    out = {}
    for tag in soup.select("script[type='application/ld+json']"):
        try:
            obj = json.loads(tag.string or "{}")
        except Exception:
            continue
        def mapo(o):
            if not isinstance(o, dict): return
            ad = o.get("address") or {}
            if isinstance(ad, dict):
                out.setdefault("addr", ", ".join(filter(None, [
                    ad.get("streetAddress",""), ad.get("addressLocality",""), ad.get("addressRegion","")
                ])).strip(", "))
        if isinstance(obj, list):
            for o in obj: mapo(o)
        else: mapo(obj)
    return out

# ---------- чистое чтение по data-name ----------
def get_by_dataname(soup: BeautifulSoup, key: str) -> Optional[str]:
    """Возвращает ЧИСТОЕ значение data-name, без лейблов."""
    wrap = soup.select_one(f'div.offer__info-item[data-name="{key}"], [data-name="{key}"]')
    if not wrap:
        return None

    # 1) нормальное значение в .offer__info-value / .parameters__value
    val = wrap.select_one(".offer__info-value, .parameters__value")
    if val:
        txt = t(val)
        return txt if txt else None

    # 2) иногда это ссылка
    link = wrap.select_one(".offer__info-value a, .parameters__value a, a")
    if link:
        txt = t(link)
        return txt if txt else None

    # 3) fallback: текст блока минус лейблы/служебки
    raw = t(wrap)
    if not raw:
        return None
    raw = re.sub(r"(?:показать на карте|Тип дома|Жилой комплекс|Год постройки)\b", "", raw, flags=re.I)
    raw = re.sub(r"\s{2,}", " ", raw).strip()
    return raw or None

# ---------- нормализация ----------
def norm_district(x: Optional[str]) -> str:
    if not x: return ""
    x = re.sub(r"(?:\bрайон\b|\bр-?н\b|\bауданы\b)\s*:?","", x, flags=re.I).strip()
    x = re.sub(r"\s{2,}", " ", x)
    return x

def parse_year(s: Optional[str]) -> int:
    if not s: return 0
    m = re.search(r"\b(19\d{2}|20\d{2}|2100)\b", s)
    return int(m.group(1)) if m else 0

# ---------- словарь и эвристики районов ----------
DISTRICTS_ALL = [
    # Астана (RU/KZ)
    "Есиль","Есіл","Алматы","Сарыарка","Сарыарқа","Байқоңыр","Байконур","Нура","Нұра",
    
]

def find_district_anywhere(text: str) -> Optional[str]:
    if not text: return None
    m = re.search(r"(?:район|р-?н|ауданы)\s*[:\-]?\s*([А-Яа-яЁёA-Za-zӘәІіҢңҒғҚқҰұҮүҺһ\- ]{3,})", text, re.I)
    if m: return norm_district(m.group(1))
    for d in DISTRICTS_ALL:
        if re.search(rf"\b{re.escape(d)}\b", text): return norm_district(d)
    return None

def get_district(soup: BeautifulSoup, ld_addr: Optional[str]) -> str:
    """
    Приоритет:
      0) .offer__location span  → 'Астана, Сарайшик р-н'
      1) data-name="map.district"
      2) data-name="map.city"
      3) JSON-LD address
      иначе: 'Не указан'
    """

    # 0) из блока offer__location
    loc = soup.select_one(".offer__location span")
    if loc:
        txt = t(loc)
        # вырезаем всё после последней запятой
        m = re.search(r",\s*([^,]+)$", txt)
        cand = (m.group(1) if m else txt)
        # убираем "показать на карте" и нормализуем
        cand = re.sub(r"показать на карте", "", cand, flags=re.I).strip()
        # если в исходном тексте после запятой был '... р-н' / '... ауданы' — это точно район
        raw_tail = (re.search(r",\s*([^,]+)$", txt).group(1) if re.search(r",\s*([^,]+)$", txt) else txt)
        if re.search(r"(р-?н|ауданы)", raw_tail, re.I):
         return norm_district(raw_tail)

    cand = norm_district(cand)
# Город 'Астана' отбрасываем, 'Алматы' НЕ отбрасываем (в Астане это район)
    if cand and cand.lower() != "астана":
     return cand
        
        
        

    # 1) data-name="map.district"
    val = get_by_dataname(soup, "map.district")
    if val:
        val = re.sub(r"показать на карте", "", val, flags=re.I).strip()
        val = norm_district(val)
        if val:
            return val

    # 2) data-name="map.city"
    city = get_by_dataname(soup, "map.city")
    if city:
        m = re.search(r",\s*([А-Яа-яЁёA-Za-z\- ]+?)\s*(?:р-?н|ауданы)?$", city)
        if m:
            val = norm_district(m.group(1))
            if val:
                return val

    # 3) JSON-LD address
    if ld_addr:
        m = re.search(r"(?:р-?н|район|ауданы)\s*[:\-]?\s*([А-Яа-яЁёA-Za-z\- ]+)", ld_addr, re.I)
        if m:
            return norm_district(m.group(1))

    return "Не указан"

# ---------------- основной парс ----------------
def parse_card(html: str, url: str, listing_id: str) -> Optional[dict]:
    s = soupify(html)
    if not (s.select_one(".offer__price") or s.find("script", type="application/ld+json") or s.select_one("[data-name]")):
        print(f"[BLOCKED] {listing_id} {url}")
        return None

    ld = json_ld(s)
    title = t(s.select_one("h1")) or t(s.select_one("[data-testid='offer-title']")) or "Без названия"

    # из title: комнаты/площадь/этаж + хвост адреса
    m = re.search(r"\b(\d+)\s*[- ]?(?:комнатн\w*|комн|к)\b", title, re.I)
    rooms = int(m.group(1)) if m else (1 if re.search(r"\bстудия\b", title, re.I) else 0)
    m = re.search(r"(\d+[.,]?\d*)\s*(?:м2|м²|кв\.?\s*м)", title, re.I)
    area_total = ffloat(m.group(1)) if m else 0.0
    fn, ft, fr = extract_floor_pair(title)
    floor_num, floors_total = fn or 0, ft or 0
    floor_raw = fr or "Не указан"

    address_tail = None
    m = re.search(r"этаж[, ]+(.*)$", title, re.I)
    tail = m.group(1).strip() if m else (title.split(",")[-1].strip() if "," in title else None)
    if tail: address_tail = re.split(r"\s+—\s+", tail, 1)[0].strip()

    # цена (meta → видимая → regex)
    price = None
    mp = s.select_one('meta[itemprop="price"][content]')
    if mp and mp.get("content"): price = only_int(mp.get("content"))
    if price is None:
        ptxt = t(s.select_one(".offer__price") or s.select_one("[data-testid='offer-price']"))
        if ptxt: price = only_int(ptxt)
    if price is None:
        m = re.search(r"(\d[\d\s]{4,})\s*₸", s.get_text(" ", strip=True))
        if m: price = only_int(m.group(1))
    price = price or 0

    # строго по data-name
    raw_building = get_by_dataname(s, "flat.building")   # монолитный/кирпичный/панельный
    raw_complex  = get_by_dataname(s, "map.complex")     # ЖК
    raw_floor    = get_by_dataname(s, "flat.floor")      # "16 из 17"
    raw_area     = get_by_dataname(s, "flat.area")
    raw_city     = get_by_dataname(s, "map.city")
    raw_street   = get_by_dataname(s, "map.street")
    raw_year     = get_by_dataname(s, "house.year")

    # уточняем площадь/этаж, если в левой колонке есть явные значения
    if raw_area:
        m = re.search(r"(\d+[.,]?\d*)", raw_area)
        if m: area_total = ffloat(m.group(1)) or area_total
    if raw_floor:
        m = re.search(r"(\d+)\s*(?:из|/)\s*(\d+)", raw_floor)
        if m:
            floor_num, floors_total = int(m.group(1)), int(m.group(2))
            floor_raw = f"{floor_num}/{floors_total} этаж"

    building_type       = (raw_building or "Не указан").strip().lower()
    residential_complex = (raw_complex  or "Не указан").strip()
    year_built          = parse_year(raw_year)

    # район — усиленный пайплайн
    district = get_district(s, ld.get("addr"))
    if district == "Не указан":
        # оставляем в лог, чтобы можно было подстроить паттерн под конкретный кейс
        print(f"[NO DISTRICT] {listing_id} -> {url}")

    address = address_tail or raw_street or ld.get("addr") or "Не указан"

    return {
        "listing_id": str(listing_id),
        "source_url": url,
        "title": title,
        "price": price,
        "rooms": rooms,
        "area_total": area_total or 0.0,
        "floor_raw": floor_raw or "Не указан",
        "floor_num": floor_num or 0,
        "floors_total": floors_total or 0,
        "address": address,
        "district": district,
        "building_type": building_type,
        "residential_complex": residential_complex,
        "year_built": year_built or 0,
    }

# ---------------- runner ----------------
def main(inp: str, outp: str, start_idx: int, max_rows: Optional[int],
         checkpoint: int, rmin: float, rmax: float):
    df = pd.read_csv(inp)
    end = min(len(df), start_idx + max_rows) if max_rows else len(df)

    seen, header = set(), False
    try:
        with open(outp, newline="", encoding="utf-8") as f:
            rdr = csv.DictReader(f); header = True
            for row in rdr:
                if row.get("listing_id"): seen.add(row["listing_id"])
    except FileNotFoundError:
        header = False

    fields = ["listing_id","source_url","title","price","rooms","area_total",
              "floor_raw","floor_num","floors_total","address","district",
              "building_type","residential_complex","year_built"]

    wrote = 0
    with open(outp,"a",newline="",encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if not header: w.writeheader()
        for i in range(start_idx, end):
            lid = str(df.loc[i,"listing_id"]); url = df.loc[i,"url"]
            if lid in seen: continue

            html = get_html(url)
            if not html or BLOCK_RE.search(html or ""):
                print(f"[SKIP BLOCK] {url}")
                time.sleep(random.uniform(rmin,rmax)); continue

            try:
                item = parse_card(html,url,lid)
                if not item:
                    time.sleep(random.uniform(rmin,rmax)); continue
            except Exception as e:
                print(f"[ERR] {lid}: {e}")
                time.sleep(random.uniform(rmin,rmax)); continue

            w.writerow(item); f.flush(); seen.add(lid); wrote += 1

            if wrote % 10 == 0: print(f"[PARSED] +{wrote} (idx {i})")
            if wrote and wrote % checkpoint == 0: print(f"[CHKPT] {wrote} -> {outp}")

            time.sleep(random.uniform(rmin,rmax))

    print(f"[DONE] wrote {wrote} -> {outp}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="links.csv")
    ap.add_argument("--out", default="krisha_raw.csv")
    ap.add_argument("--start-idx", type=int, default=0)
    ap.add_argument("--max-rows", type=int, default=None)
    ap.add_argument("--checkpoint", type=int, default=250)
    ap.add_argument("--rate-min", type=float, default=5.0)
    ap.add_argument("--rate-max", type=float, default=10.0)
    a = ap.parse_args()
    main(a.input,a.out,a.start_idx,a.max_rows,a.checkpoint,a.rate_min,a.rate_max)