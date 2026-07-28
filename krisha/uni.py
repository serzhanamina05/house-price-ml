import pandas as pd
from xml.etree import ElementTree as ET

# Path to your KML file
kml_path = "universities.kml"

tree = ET.parse(kml_path)
root = tree.getroot()

# KML uses namespaces — this helps find the correct tags
ns = {'kml': 'http://www.opengis.net/kml/2.2'}

data = []
for placemark in root.findall(".//kml:Placemark", ns):
    name = placemark.find("kml:name", ns)
    coord = placemark.find(".//kml:coordinates", ns)
    if coord is not None and name is not None:
        # coordinates look like: "71.430412,51.128003,0"
        lon, lat, *_ = coord.text.strip().split(",")
        data.append({
            "name": name.text.strip(),
            "lat": float(lat),
            "lon": float(lon)
        })

# Save to CSV
df = pd.DataFrame(data)
df.to_csv("unis_astana.csv", index=False)
print(f"[✅] Saved {len(df)} parks to parks_astana.csv")