import pandas as pd
from geopy.geocoders import Nominatim  
from time import sleep
import numpy as np
from sklearn.neighbors import BallTree

# ===== 1) ЖИЛЬЁ =====
df = pd.read_csv("raw_p7.csv")

# 🧹 Очистка адресов
df["address"] = df["address"].astype(str)
df["address"] = df["address"].str.replace("жил. комплекс", "", regex=False)
df["address"] = df["address"].str.replace("ЖК", "", regex=False)
df["address"] = df["address"].str.replace(r"[^А-Яа-яA-Za-z0-9.,\- ]", "", regex=True)
df["address"] = df["address"].str.strip()

# ===== Геокодирование (fallback: residential_complex) =====
geolocator = Nominatim(user_agent="krisha_geocoder")
lats, lons = [], []

for _, row in df.iterrows():
    addr = row["address"]
    complex_name = str(row.get("residential_complex", "") or "").strip()

    loc = None
    try:
        if addr and addr.lower() != "nan":
            loc = geolocator.geocode(addr + ", Астана, Казахстан", timeout=10)
    except Exception:
        pass

    if loc is None and complex_name and complex_name.lower() != "nan":
        try:
            loc = geolocator.geocode(complex_name + ", Астана, Казахстан", timeout=10)
        except Exception:
            pass

    if loc:
        lats.append(loc.latitude)
        lons.append(loc.longitude)
    else:
        lats.append(None)
        lons.append(None)
    sleep(1.2)

df["lat"] = lats
df["lon"] = lons

# ===== 2) Центр и аэропорт =====
C_LAT, C_LON = 51.128008, 71.430411
A_LAT, A_LON = 51.027000, 71.466000

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    lat1 = np.radians(lat1.astype(float))
    lon1 = np.radians(lon1.astype(float))
    lat2 = np.radians(lat2)
    lon2 = np.radians(lon2)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat/2.0)**2 + np.cos(lat1)*np.cos(lat2)*np.sin(dlon/2.0)**2
    return 2 * R * np.arcsin(np.sqrt(a))

df["dist_city_center_km"] = np.round(haversine_km(df["lat"], df["lon"], C_LAT, C_LON), 3)
df["dist_airport_km"]     = np.round(haversine_km(df["lat"], df["lon"], A_LAT, A_LON), 3)

# ===== 3) Парки =====
parks = pd.read_csv("parks_astana.csv").dropna(subset=["lat", "lon"]).copy()
parks_rad = np.deg2rad(parks[["lat", "lon"]].to_numpy())
tree = BallTree(parks_rad, metric="haversine")

mask_ok = df["lat"].notna() & df["lon"].notna()
pts_rad = np.deg2rad(df.loc[mask_ok, ["lat", "lon"]].to_numpy())

dist_rad, idx = tree.query(pts_rad, k=1)
dist_km = dist_rad[:, 0] * 6371.0

nearest_park_names = pd.Series(index=df.index, dtype="object")
nearest_park_dists = pd.Series(index=df.index, dtype="float")

nearest_park_names.loc[mask_ok] = parks.iloc[idx[:, 0]]["name"].to_numpy()
nearest_park_dists.loc[mask_ok] = np.round(dist_km, 3)

df["nearest_park_name"] = nearest_park_names
df["dist_park_km"] = nearest_park_dists

# ===== 4) Частные школы =====
priv_schools = pd.read_csv("private_schools_astana.csv").dropna(subset=["lat", "lon"]).copy()
priv_tree = BallTree(np.deg2rad(priv_schools[["lat", "lon"]]), metric="haversine")

dist_rad, idx = priv_tree.query(pts_rad, k=1)
dist_km = dist_rad[:, 0] * 6371.0

nearest_priv_addr = pd.Series(index=df.index, dtype="object")
nearest_priv_dists = pd.Series(index=df.index, dtype="float")

nearest_priv_addr.loc[mask_ok] = priv_schools.iloc[idx[:, 0]]["address"].to_numpy()
nearest_priv_dists.loc[mask_ok] = np.round(dist_km, 3)

df["nearest_private_school_address"] = nearest_priv_addr
df["dist_private_school_km"] = nearest_priv_dists

# ===== 5) Гос школы =====
schools = pd.read_csv("state_schools_astana.csv", encoding="utf-8-sig")
lat_col  = next(c for c in schools.columns if "lat" in c.lower())
lon_col  = next(c for c in schools.columns if "lon" in c.lower() or "long" in c.lower())
addr_col = next(c for c in schools.columns if "address" in c.lower() or "адрес" in c.lower())

schools["lat"] = pd.to_numeric(schools[lat_col], errors="coerce")
schools["lon"] = pd.to_numeric(schools[lon_col], errors="coerce")
schools = schools.dropna(subset=["lat", "lon"]).copy()

schools_rad = np.deg2rad(schools[["lat", "lon"]].to_numpy())
sch_tree = BallTree(schools_rad, metric="haversine")

sch_dist_rad, sch_idx = sch_tree.query(pts_rad, k=1)
sch_dist_km = sch_dist_rad[:, 0] * 6371.0

nearest_state_school_addr = pd.Series(index=df.index, dtype="object")
nearest_state_school_dist = pd.Series(index=df.index, dtype="float")

nearest_state_school_addr.loc[mask_ok] = schools.iloc[sch_idx[:,0]][addr_col].to_numpy()
nearest_state_school_dist.loc[mask_ok] = np.round(sch_dist_km, 3)

df["nearest_state_school_address"] = nearest_state_school_addr
df["dist_state_school_km"] = nearest_state_school_dist

# ===== 6) Университеты =====
universities = pd.read_csv("unis_astana.csv").dropna(subset=["lat", "lon"]).copy()

# Строим BallTree
uni_tree = BallTree(np.deg2rad(universities[["lat", "lon"]]), metric="haversine")

# Для квартир с координатами
uni_dist_rad, uni_idx = uni_tree.query(pts_rad, k=1)
uni_dist_km = uni_dist_rad[:, 0] * 6371.0

# Создаём Series для имени и дистанции
nearest_uni_name = pd.Series(index=df.index, dtype="object")
nearest_uni_dists = pd.Series(index=df.index, dtype="float")

nearest_uni_name.loc[mask_ok] = universities.iloc[uni_idx[:, 0]]["name"].to_numpy()
nearest_uni_dists.loc[mask_ok] = np.round(uni_dist_km, 3)

# Добавляем колонки в итоговый датасет
df["nearest_university_name"] = nearest_uni_name
df["dist_university_km"] = nearest_uni_dists

# --- Университетская плотность и средняя дистанция (робастно) ---
R_EARTH = 6371.0

radius_km = 3.0
epsilon_km = 0.25
radius_rad = (radius_km + epsilon_km) / R_EARTH

uni_density = pd.Series(0, index=df.index, dtype="int")
if mask_ok.any():
    counts = uni_tree.query_radius(pts_rad, r=radius_rad, count_only=True)
    uni_density.loc[mask_ok] = counts.astype(int)

    fb_radius_km = 3.0
    fb_radius_rad = fb_radius_km / R_EARTH
    fb_counts = uni_tree.query_radius(pts_rad, r=fb_radius_rad, count_only=True)
    fix_zero = (uni_density.loc[mask_ok].values == 0) & (fb_counts > 0)
    uni_density.loc[mask_ok] = np.where(fix_zero, 1, uni_density.loc[mask_ok].values)

df["university_density_3km"] = uni_density

if mask_ok.any() and len(universities) > 0:
    k = min(3, len(universities))
    dist_rad_k, idx_k = uni_tree.query(pts_rad, k=k)
    dist_km_k = dist_rad_k * R_EARTH
    mean_vals = dist_km_k.mean(axis=1)
    mean_top3 = pd.Series(index=df.index, dtype="float")
    mean_top3.loc[mask_ok] = np.round(mean_vals, 3)
    df["mean_dist_top3_unis_km"] = mean_top3
else:
    df["mean_dist_top3_unis_km"] = np.nan

# ===== 7) Сохранить =====
df.to_csv("geocoded_full7.csv", index=False)
print("[✅] wrote geocoded_full7.csv with all distances and nearest objects")