import pandas as pd
import numpy as np

# Load your geocoded dataset
df = pd.read_csv("geocoded_full_fixed.csv")

# 1) Ensure latitude and longitude are numeric
df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
df["lon"] = pd.to_numeric(df["lon"], errors="coerce")

# 2) Drop rows with missing coordinates
before = len(df)
df = df.dropna(subset=["lat", "lon"]).reset_index(drop=True)
print(f"Removed rows with missing coordinates: {before - len(df)} (remaining {len(df)})")

# 3) Remove rows with coordinates outside valid Earth bounds
before = len(df)
df = df[(df["lat"].between(-90, 90)) & (df["lon"].between(-180, 180))].reset_index(drop=True)
print(f"Removed invalid coordinate ranges: {before - len(df)} (remaining {len(df)})")

# 4) Keep only points within Astana bounding box
ASTANA_LAT_MIN, ASTANA_LAT_MAX = 51.00, 51.35
ASTANA_LON_MIN, ASTANA_LON_MAX = 71.20, 71.75

bbox_mask = (
    (df["lat"] >= ASTANA_LAT_MIN) & (df["lat"] <= ASTANA_LAT_MAX) &
    (df["lon"] >= ASTANA_LON_MIN) & (df["lon"] <= ASTANA_LON_MAX)
)
before = len(df)
df = df[bbox_mask].reset_index(drop=True)
print(f"Removed points outside Astana bounding box: {before - len(df)} (remaining {len(df)})")

# 5) Optional: radial check from city center (within ~35 km)
C_LAT, C_LON = 51.128008, 71.430411  # Astana center
R_EARTH = 6371.0
radius_km = 35.0

def haversine_km(lat1, lon1, lat2, lon2):
    lat1 = np.radians(lat1.astype(float))
    lon1 = np.radians(lon1.astype(float))
    lat2 = np.radians(lat2)
    lon2 = np.radians(lon2)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2.0) ** 2
    return 2 * R_EARTH * np.arcsin(np.sqrt(a))

distances = haversine_km(df["lat"], df["lon"], C_LAT, C_LON)
mask = distances <= radius_km

before = len(df)
df = df[mask].reset_index(drop=True)
print(f"Removed points outside {radius_km} km radius: {before - len(df)} (remaining {len(df)})")

# 6) Save cleaned dataset
df.to_csv("geocoded_full_astana_clean.csv", index=False)
print("Saved cleaned dataset: geocoded_full_astana_clean.csv")