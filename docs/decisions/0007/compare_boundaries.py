"""Compare the current COD boundaries with older ones to find changed units.

See ../0007-changed-boundaries-in-global-pcodes.md. Run in this directory with:

    uv run --no-project --with shapely --with pyproj compare_boundaries.py DATA_DIR

Boundaries are downloaded to DATA_DIR if they aren't already there (over 1 GB).
Results are written to changed_boundaries.csv. The in_changed_pcodes column says if
a unit is in changed_pcodes.txt, the units whose p-codes the pipelines leave blank.
"""

import argparse
import csv
import difflib
import io
import json
import unicodedata
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pyproj import Transformer
from shapely import make_valid, transform
from shapely.geometry import shape
from shapely.strtree import STRtree

# Older boundaries: a fixed snapshot of geoBoundaries (gbOpen)
OLD_URL = (
    "https://www.geoboundaries.org/data/snapshots/"
    "1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/"
    "gbOpen/{iso3}/ADM{level}/geoBoundaries-{iso3}-ADM{level}.geojson"
)
# Current boundaries: the COD on HDX, which has the new global p-codes
NEW_URL = "https://data.humdata.org/api/3/action/package_show?id=cod-ab-{iso3}"
HEADERS = {"User-Agent": "hdx-compare-boundaries"}
COUNTRIES = {
    "AGO": (1, 2),
    "BDI": (1, 2),
    "BEN": (1, 2),
    "BFA": (1, 2),
    "BOL": (1, 2),
    "CAF": (1, 2),
    "COD": (1, 2),
    "DJI": (1, 2),
    "ETH": (1, 2),
    "GEO": (1, 2),
    "KGZ": (1, 2),
    "KHM": (1, 2),
    "MDG": (1, 2),
    "MLI": (1, 2),
    "MOZ": (1, 2),
    "MRT": (1, 2),
    "NAM": (1, 2),
    "PRY": (1, 2),
    "VNM": (1,),
}
THRESHOLD = 0.25
FIELDS = (
    "pcode",
    "name",
    "old_name",
    "paired_by",
    "old_area_now_elsewhere",
    "current_area_from_elsewhere",
    "changed",
    "in_changed_pcodes",
)

to_equal_area = Transformer.from_crs(4326, "ESRI:54034", always_xy=True).transform


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=600) as response:
        return response.read()


def download(folder: Path, iso3: str) -> None:
    for level in COUNTRIES[iso3]:
        path = folder / f"{iso3}-{level}-old.geojson"
        if not path.exists():
            path.write_bytes(fetch(OLD_URL.format(iso3=iso3, level=level)))
    paths = {level: folder / f"{iso3}-{level}-new.geojson" for level in COUNTRIES[iso3]}
    if all(path.exists() for path in paths.values()):
        return
    dataset = json.loads(fetch(NEW_URL.format(iso3=iso3.lower())))["result"]
    url = next(x["url"] for x in dataset["resources"] if x["format"] == "GeoJSON")
    with zipfile.ZipFile(io.BytesIO(fetch(url))) as archive:
        for level, path in paths.items():
            suffix = f"admin{level}.geojson"
            name = next(x for x in archive.namelist() if x.endswith(suffix))
            path.write_bytes(archive.read(name))


def read(path: Path) -> list[tuple[dict, object]]:
    units = []
    for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
        if feature["geometry"]:
            geometry = make_valid(shape(feature["geometry"]))
            geometry = transform(geometry, to_equal_area, interleaved=False)
            geometry = geometry.simplify(50).buffer(0)
            units.append((feature["properties"], geometry))
    return units


def normalise(name: str) -> str:
    name = unicodedata.normalize("NFKD", name.lower())
    return "".join(c for c in name if c.isalnum() and c.isascii())


def compare(folder: Path, iso3: str, level: int) -> list[dict]:
    old = read(folder / f"{iso3}-{level}-old.geojson")
    new = read(folder / f"{iso3}-{level}-new.geojson")
    old_tree = STRtree([geometry for _, geometry in old])
    old_names = [normalise(properties["shapeName"]) for properties, _ in old]
    new_tree = STRtree([geometry for _, geometry in new])
    rows = []
    for index, (properties, geometry) in enumerate(new):
        name = properties[f"adm{level}_name"]
        overlaps = {
            int(i): geometry.intersection(old[i][1]).area
            for i in old_tree.query(geometry)
        }
        overlaps = {i: area for i, area in overlaps.items() if area > 0}
        if not overlaps:
            continue
        # The old unit is the overlapping one with the same or most similar name
        # as sources are matched on names, otherwise the one that covers most of it
        target = normalise(name)
        similarity = {
            i: difflib.SequenceMatcher(None, target, old_names[i]).ratio()
            for i in overlaps
        }
        best = max(overlaps, key=lambda i: (similarity[i], overlaps[i]))
        paired_by = "name"
        if similarity[best] < 0.8:
            best = max(overlaps, key=overlaps.get)
            paired_by = "area"
        old_geometry = old[best][1]
        elsewhere = sum(
            old_geometry.intersection(new[i][1]).area
            for i in new_tree.query(old_geometry)
            if i != index
        )
        # Area that is outside all units eg. because of a different coastline is
        # not counted
        lost = min(elsewhere / old_geometry.area, 1)
        gained = sum(area for i, area in overlaps.items() if i != best)
        gained = min(gained / geometry.area, 1)
        rows.append(
            {
                "pcode": properties[f"adm{level}_pcode"],
                "name": name,
                "old_name": old[best][0]["shapeName"],
                "paired_by": paired_by,
                "old_area_now_elsewhere": round(lost, 3),
                "current_area_from_elsewhere": round(gained, 3),
                "changed": "Y" if max(lost, gained) >= THRESHOLD else "N",
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--countries", nargs="+", default=list(COUNTRIES))
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    for iso3 in args.countries:
        download(args.folder, iso3)
    jobs = [(iso3, level) for iso3 in args.countries for level in COUNTRIES[iso3]]
    with ProcessPoolExecutor(6) as executor:
        futures = [executor.submit(compare, args.folder, *job) for job in jobs]
        rows = [row for future in futures for row in future.result()]
    rows.sort(key=lambda row: row["pcode"])
    folder = Path(__file__).parent
    listed = set((folder / "changed_pcodes.txt").read_text().split())
    for row in rows:
        row["in_changed_pcodes"] = "Y" if row["pcode"] in listed else "N"
    output = folder / "changed_boundaries.csv"
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
