import pandas as pd
import re

INPUT  = "private_schools_merged.csv"
OUTPUT = "private_schools_astana.csv"

# возможные имена колонок
NAME_CANDS = [
    r"^name$", r"наимен", r"организац", r"школ", r"учрежден"
]
ADDR_CANDS = [
    r"^address$", r"адрес", r"юр(идический)?\s*адрес"
]
LAT_CANDS  = [r"^lat$", r"широта", r"geo_?lat", r"коорд.*y", r"\by\b"]
LON_CANDS  = [r"^lon$", r"долгота", r"geo_?lon", r"коорд.*x", r"\bx\b"]

def pick_col(columns, patterns):
    cols = []
    for p in patterns:
        rx = re.compile(p, re.I)
        cols += [c for c in columns if rx.search(c)]
    return cols[0] if cols else None

df = pd.read_csv(INPUT)

# 1) фильтр ровно по 'г.Астана' (в любой колонке)
mask = df.apply(lambda s: s.astype(str).eq("г.Астана"), axis=1).any(axis=1)
df = df[mask].copy()

# 2) подобрать колонки
name_col = pick_col(df.columns, NAME_CANDS)
addr_col = pick_col(df.columns, ADDR_CANDS)
lat_col  = pick_col(df.columns, LAT_CANDS)
lon_col  = pick_col(df.columns, LON_CANDS)

missing = [("name", name_col), ("address", addr_col), ("lat", lat_col), ("lon", lon_col)]
missing = [k for k,v in missing if v is None]
if missing:
    raise SystemExit(f"Не нашла колонки: {', '.join(missing)}. Переименуй их вручную и запусти снова.")

# 3) сформировать итоговый датасет
out = df[[name_col, addr_col, lat_col, lon_col]].rename(columns={
    name_col: "name",
    addr_col: "address",
    lat_col: "lat",
    lon_col: "lon",
})

# привести координаты к числам (если разделитель запятая)
out["lat"] = pd.to_numeric(out["lat"].astype(str).str.replace(",", "."), errors="coerce")
out["lon"] = pd.to_numeric(out["lon"].astype(str).str.replace(",", "."), errors="coerce")

out.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
print(f"[✅] Сохранено {len(out)} строк -> {OUTPUT}")