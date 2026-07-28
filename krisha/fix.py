import pandas as pd
from geopy.geocoders import Nominatim
from time import sleep

# Load dataset
df = pd.read_csv("geocoded_full_merged.csv")

# --- 1. Clean invalid floor data ---
df = df.rename(columns={
    'floor_num': 'floor_num',
    'floors_total': 'floors_total'
})

# Convert to numeric
df['floor_num'] = pd.to_numeric(df['floor_num'], errors='coerce')
df['floors_total'] = pd.to_numeric(df['floors_total'], errors='coerce')

before = len(df)

# Remove rows with missing or invalid floors
df = df.dropna(subset=['floor_num', 'floors_total'])
df = df[(df['floor_num'] > 0) & (df['floors_total'] > 0)]
df = df[df['floor_num'] <= df['floors_total']]

after = len(df)
print(f"Deleted {before - after} rows, remaining {after}")

# --- 2. Fill missing coordinates using the address field ---
geolocator = Nominatim(user_agent="geo_fix_full")

missing_mask = df['lat'].isna() | df['lon'].isna()
print("Rows missing coordinates:", missing_mask.sum())

for i, row in df[missing_mask].iterrows():
    addr = str(row.get('address', '')).strip()
    if not addr or addr.lower() == 'nan':
        continue
    try:
        location = geolocator.geocode(addr + ", Астана, Казахстан", timeout=10)
        if location:
            df.at[i, 'lat'] = location.latitude
            df.at[i, 'lon'] = location.longitude
    except Exception as e:
        print(f"Error at row {i}: {e}")
    sleep(1.2)  # delay to respect Nominatim rate limits

# --- 3. Save updated file ---
df.to_csv("geocoded_full_fixed.csv", index=False)
print("Saved as geocoded_full_fixed.csv")

# Check how many are still missing
missing_after = (df['lat'].isna() | df['lon'].isna()).sum()
print("Remaining missing coordinates:", missing_after)