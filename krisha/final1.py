# finalize_dataset.py
import pandas as pd
import numpy as np

# ========= CONFIG =========
IN_PATH  = "geocoded_full_astana_final.csv"          # input CSV
OUT_PATH = "geocoded_full_astana_final1.csv"    # output CSV

# Astana coordinate guardrail (rough bounding box)
ASTANA_LAT_MIN, ASTANA_LAT_MAX = 51.00, 51.30
ASTANA_LON_MIN, ASTANA_LON_MAX = 71.20, 71.70

# Outlier guards (adjust if needed)
MIN_AREA_M2, MAX_AREA_M2 = 10, 500                # m²
MIN_PRICE,  MAX_PRICE    = 1_000_000, 500_000_000 # KZT
MAX_PRICE_PER_M2         = 2_000_000              # KZT/m²

# ========= LOAD =========
df = pd.read_csv(IN_PATH)
print(f"Loaded: {IN_PATH}")
print(f"Initial rows: {len(df)}")

# ========= OPTIONAL DEDUP =========
# If you have a true unique property id column, put its name here (e.g., "id").
# If not, this step is skipped safely.
id_col = next((c for c in df.columns if c.lower() in ("id", "listing_id", "ad_id")), None)
if id_col:
    before = len(df)
    df = df.drop_duplicates(subset=[id_col], keep="last")
    print(f"Deduplicated by '{id_col}': removed {before - len(df)} rows, left {len(df)}")
else:
    print("No id column detected; skipping deduplication.")

# ========= COORDINATES CHECK =========
# Standardize coordinate columns if needed
lat_col = next((c for c in df.columns if c.lower() in ("lat", "latitude")), None)
lon_col = next((c for c in df.columns if c.lower() in ("lon", "long", "longitude")), None)
if not lat_col or not lon_col:
    raise ValueError("Latitude/longitude columns not found. Expected columns like 'lat' and 'lon'.")

df[lat_col] = pd.to_numeric(df[lat_col], errors="coerce")
df[lon_col] = pd.to_numeric(df[lon_col], errors="coerce")

print(f"Missing latitude: {df[lat_col].isna().sum()}")
print(f"Missing longitude: {df[lon_col].isna().sum()}")

# Drop rows outside Astana bounds (and NaNs)
before = len(df)
mask_astana = (
    df[lat_col].between(ASTANA_LAT_MIN, ASTANA_LAT_MAX)
    & df[lon_col].between(ASTANA_LON_MIN, ASTANA_LON_MAX)
)
df = df[mask_astana].reset_index(drop=True)
print(f"Removed non-Astana or NaN coords: {before - len(df)} rows, left {len(df)}")

# ========= FLOORS CLEANING =========
# Try to locate floor columns robustly
floor_num_col = next((c for c in df.columns if c.lower() in ("floor_num", "floor", "etazh", "floornumber")), None)
floor_tot_col = next((c for c in df.columns if c.lower() in ("floors_total", "floors", "totalfloors", "etazhey")), None)

if floor_num_col and floor_tot_col:
    df[floor_num_col] = pd.to_numeric(df[floor_num_col], errors="coerce")
    df[floor_tot_col] = pd.to_numeric(df[floor_tot_col], errors="coerce")

    before = len(df)
    # Remove zero/negative floors and inconsistent floor > total
    df = df.dropna(subset=[floor_num_col, floor_tot_col])
    df = df[(df[floor_num_col] > 0) & (df[floor_tot_col] > 0)]
    df = df[df[floor_num_col] <= df[floor_tot_col]]
    print(f"Floors cleaned: removed {before - len(df)} rows, left {len(df)}")
else:
    print("Floor columns not both found; skipping floors cleaning.")

# ========= PRICE / AREA / PRICE_PER_M2 =========
# Detect price column
price_col = next((c for c in df.columns if "price" in c.lower()), None)
if not price_col:
    raise ValueError("Price column not found (expected a column containing 'price').")

# Detect area column (prefer 'area_total' if present)
area_candidates = [c for c in df.columns if "area" in c.lower()]
area_total_col = next((c for c in area_candidates if "total" in c.lower()), None)
area_col = area_total_col or (area_candidates[0] if area_candidates else None)
if not area_col:
    raise ValueError("Area column not found (expected a column containing 'area').")

# Convert numeric
df[price_col] = pd.to_numeric(df[price_col], errors="coerce")
df[area_col]  = pd.to_numeric(df[area_col],  errors="coerce")

# Filter impossible values
before = len(df)
df = df[(df[area_col] >= MIN_AREA_M2) & (df[area_col] <= MAX_AREA_M2)]
df = df[(df[price_col] >= MIN_PRICE) & (df[price_col] <= MAX_PRICE)]
print(f"Price/area guards: removed {before - len(df)} rows, left {len(df)}")

# Compute price per m²
df["price_per_m2"] = np.where(df[area_col] > 0, df[price_col] / df[area_col], np.nan).round(2)

# Filter extreme price_per_m2 outliers
before = len(df)
df = df[(df["price_per_m2"].notna()) & (df["price_per_m2"] <= MAX_PRICE_PER_M2)]
print(f"price_per_m2 outliers: removed {before - len(df)} rows, left {len(df)}")

# ========= OPTIONAL COLUMN DROPS =========
# Drop raw address if you do not need it downstream
if "address" in df.columns:
    df = df.drop(columns=["address"])
    print("Dropped 'address' column.")

# ========= SAVE =========
df.to_csv(OUT_PATH, index=False)
print(f"Saved cleaned dataset with price_per_m2: {OUT_PATH}")

# ========= QUICK SUMMARY =========
print("\nSummary:")
print("Rows:", len(df))
print("price_per_m2 describe():")
print(df["price_per_m2"].describe())