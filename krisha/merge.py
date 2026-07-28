import pandas as pd
import glob
import os

path = os.path.expanduser("~/Desktop/dataset_diploma")
files = sorted(glob.glob(os.path.join(path, "geocoded_full*.csv")))

if not files:
    print("❌ Нет файлов, начинающихся с geocoded_full_p1")
else:
    print(f"[*] Найдено {len(files)} файлов:")
    for f in files:
        print("   ", os.path.basename(f))

    dfs = []
    for f in files:
        try:
            df = pd.read_csv(f, encoding="utf-8")
            dfs.append(df)
            print(f"[+] {os.path.basename(f)} ({len(df)} строк)")
        except Exception as e:
            print(f"[!] Ошибка при чтении {f}: {e}")

    if dfs:
        merged = pd.concat(dfs, ignore_index=True)
        if "id" in merged.columns:
            merged.drop_duplicates(subset=["id"], keep="last", inplace=True)
        else:
            merged.drop_duplicates(inplace=True)
        out_path = os.path.join(path, "geocoded_full_merged.csv")
        merged.to_csv(out_path, index=False, encoding="utf-8-sig")
        print(f"\n✅ Объединено {len(merged)} строк → {out_path}")
    else:
        print("⚠️ Нет валидных файлов для объединения.")