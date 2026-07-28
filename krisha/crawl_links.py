import time, random, csv, re, argparse
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

BASE = "https://krisha.kz"
HEAD = {"User-Agent": "AcademicResearchBot/1.0 (+youremail@example.com)",
        "Accept-Language": "ru-RU,ru;q=0.9"}

def get_html(url, params=None, retries=3):
    for i in range(retries):
        try:
            r = requests.get(url, headers=HEAD, params=params, timeout=30)
            if r.status_code == 200: return r.text
            if r.status_code in (429,403,503): time.sleep(10*(i+1))
            else: time.sleep(3)
        except Exception:
            time.sleep(5*(i+1))
    return None

def parse_list(html):
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for a in soup.select("a.a-card__title"):
        href = a.get("href"); 
        if not href: continue
        url = urljoin(BASE, href)
        m = re.search(r"/show/(\d+)", url)
        if m: out.append((m.group(1), url))
    return out

def crawl(search_url, start, end, out_csv, append):
    mode = "a" if append else "w"
    seen = set()
    if append:
        try:
            with open(out_csv, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f): seen.add(row["listing_id"])
        except FileNotFoundError:
            pass

    with open(out_csv, mode, newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if not append: w.writerow(["listing_id","url"])
        for p in range(start, end+1):
            html = get_html(search_url, params={"page": p})
            if not html:
                print(f"[WARN] page {p}: no html"); time.sleep(random.uniform(2,4)); continue
            links = parse_list(html)
            added=0
            for lid,u in links:
                if lid in seen: continue
                w.writerow([lid,u]); seen.add(lid); added+=1
            print(f"[OK] page {p}: +{added} (total={len(seen)})")
            time.sleep(random.uniform(1.0,2.0))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--search-url", default="https://krisha.kz/prodazha/kvartiry/astana/")
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--end", type=int, required=True)
    ap.add_argument("--out", default="links.csv")
    ap.add_argument("--append", action="store_true")
    args = ap.parse_args()
    crawl(args.search_url, args.start, args.end, args.out, args.append)