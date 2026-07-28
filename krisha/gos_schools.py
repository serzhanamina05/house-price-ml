import pandas as pd
import re

# Загружаем файл (пробуем оба кодека)
try:
    df = pd.read_csv("stateschools.csv", encoding="utf-8-sig")
except UnicodeDecodeError:
    df = pd.read_csv("stateschools.csv", encoding="cp1251")

# Оставляем только строки, где в названии города или адресе упоминается Астана / Нур-Султан
CITY_PAT = re.compile(r"(Астана|г\.?\s*Астана|Нур[-\s]?Султан|Nur[-\s]?Sultan)", re.I)
mask = df.astype(str).apply(lambda x: x.str.contains(CITY_PAT, na=False)).any(axis=1)
df = df[mask].copy()

# Сохраняем только нужные поля, если есть
keep_cols = [c for c in df.columns if any(k in c.lower() for k in ["address", "адрес", "lat", "lon", "шир", "дол"])]
df = df[keep_cols]

df.to_csv("state_schools_astana.csv", index=False, encoding="utf-8-sig")
print(f"[✅] Сохранено {len(df)} строк -> state_schools_astana.csv")