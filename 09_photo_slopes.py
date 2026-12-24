import time
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from common import DATA, TABLES
from photo import measure, tilt_and_roll

PHOTOS = DATA / "photos"


def slope(photo):
    gravity = np.array([photo.gravity_x, photo.gravity_y, photo.gravity_z])
    if np.isnan(gravity).any():  # another camera
        return {}
    result = measure(PHOTOS / f"{photo.picture}.jpg", tilt_and_roll(gravity), photo.direction)
    return {k: result[k] for k in ["slope", "error", "vertical_lines", "spread", "azimuth"]} if result else {}


photos = pd.read_csv(PHOTOS / "photos.csv", float_precision="round_trip")
for photo in photos.drop_duplicates("picture").itertuples():
    path = PHOTOS / f"{photo.picture}.jpg"
    if not path.exists():
        url = f"https://{photo.server}/api/pictures/{photo.picture}/sd.jpg"
        path.write_bytes(urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
        time.sleep(0.25)

result = pd.DataFrame(Parallel(n_jobs=-1)(delayed(slope)(photo) for photo in photos.itertuples()))
photos = photos[["photo", "picture", "use", "u", "v", "key", "direction"]].join(result)
photos["accepted"] = ((photos.error <= 1.5) & (photos.vertical_lines >= 8) & (photos.spread >= 600)
                      & ((photos.azimuth - photos.direction).abs() <= 10))
photos.to_csv(TABLES / "photo_slopes.csv", index=False)
print(photos.groupby("use").accepted.agg(["size", "sum"]))
