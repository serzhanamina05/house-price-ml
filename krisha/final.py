import pandas as pd
import numpy as np

# Load dataset
df = pd.read_csv("geocoded_full_astana_clean.csv")

# 1) Drop 'address' column if it exists
if "address" in df.columns:
    df = df.drop(columns=["address"])
    print("Dropped 'address' column.")
else:
    print("No 'address' column found.")

# 2) Detect columns for price and area
df["price"] = pd.to_numeric(df["price"], errors="coerce")
df["area_total"] = pd.to_numeric(df["area_total"], errors="coerce")

# 3) Compute price per square meter
df["price_per_m2"] = np.where(df["area_total"] > 0, df["price"] / df["area_total"], np.nan)
df["price_per_m2"] = df["price_per_m2"].round(2)


# 5) Drop rows with missing coordinates (if still any)
df = df.dropna(subset=["lat", "lon"]).reset_index(drop=True)

# 6) Save final cleaned dataset
df.to_csv("geocoded_full_astana_final.csv", index=False)
print(f"Saved cleaned dataset with price_per_m2: geocoded_full_astana_final.csv")

# Check result
print(df[["price_per_m2"]].describe())