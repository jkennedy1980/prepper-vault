# Offline US Map

A self-contained street map of the United States that runs from a hard drive with
no internet. Built on OpenStreetMap data, Protomaps vector tiles, and MapLibre.

```
maps/
├── serve.py                  # local web server (Python stdlib, no installs)
├── config.sh                 # MAPS_DATA location (default: maps/data on the drive in ../drive.conf)
├── viewer/
│   ├── index.html            # the map page
│   └── vendor/               # MapLibre, pmtiles.js, styles, fonts, sprites (~15 MB)
├── scripts/
│   ├── fetch-viewer-assets.sh   # refresh vendor/ (run online)
│   ├── extract-us-pmtiles.sh    # download US map tiles (~20 GB)
│   ├── download-osm.sh          # optional raw OSM archive (~12 GB)
│   └── us-region.geojson        # lower 48 + AK + HI + PR/USVI
└── data/                     # on the drive: the big files
    ├── tiles/us.pmtiles
    └── raw/us-YYMMDD.osm.pbf
```

## Setup (while online)

```bash
brew install pmtiles                                  # one-time
# Big files go to maps/data on the prepper drive named in ../drive.conf.
# PREPPER_DRIVE=local keeps them in ./data here; MAPS_DATA=/some/folder overrides both.

./scripts/fetch-viewer-assets.sh                      # ~15 MB, already done once
./scripts/extract-us-pmtiles.sh --dry-run             # show size without downloading
./scripts/extract-us-pmtiles.sh                       # ~20 GB, full street detail
./scripts/download-osm.sh                             # optional: raw OSM, ~12.3 GB
```

Sizes measured on 2026-12-02:

| What | Size |
|---|---|
| US tiles, zoom 0–15 (every street, building, POI) | ~20 GB |
| US tiles, `--maxzoom=13` (roads + towns, fewer details) | ~4.7 GB |
| Raw US OSM `.pbf` (Geofabrik) | ~12.3 GB |

Both downloads are safe to re-run: `download-osm.sh` resumes partial downloads, and
`extract-us-pmtiles.sh` overwrites `us.pmtiles` with a fresh build.

## Use (offline)

On any computer, with nothing installed: run the start script in `../tools/`, then open
`http://localhost:47080/maps/viewer/`. See `../APPLICATIONS.md`. For this to work,
the tiles must be in `maps/data/tiles/` on the drive.

If Python 3 is available, `serve.py` works too:

```bash
python3 serve.py --data /Volumes/YourDrive/maps-data
# open http://localhost:47080
```

- **Click** the map to drop a pin and show its lat/lon. Click the coordinates to copy them.
- The **⊙ button** shows your GPS position, if the device has a location source.
- The style menu switches between light, dark, and other themes.
- `python3 serve.py --lan` lets phones and laptops on the same Wi-Fi or hotspot open the map
  at the LAN address it prints.
- Extra tile files go in `tiles/` and load with `?file=us.pmtiles,other.pmtiles`.

Fully portable setup: copy this whole `maps/` folder onto the drive with `data/` inside it.
Any computer with Python 3 can then run `python3 serve.py` from the drive.

## Updating

Re-run `extract-us-pmtiles.sh` and `download-osm.sh` while online. Protomaps
publishes a new build every day. The build date used is saved in `tiles/us.pmtiles.build`.
If you upgrade `@protomaps/basemaps`, pull fresh tiles too, because the style and tile schema
versions go together.

## Not included yet (possible next steps)

- **Routing / directions**: GraphHopper or Valhalla built from the raw `.pbf`.
- **Address search**: Photon (lighter) or Nominatim, also built from the `.pbf`.
- **Terrain**: USGS 3DEP elevation turned into hillshade or contour tiles.
- **Phones**: OsmAnd or Organic Maps with downloaded state maps.

## Notes

- `serve.py` exists because PMTiles needs HTTP Range requests, which
  `python -m http.server` doesn't support. It binds to localhost unless you pass `--lan`.
- Data © OpenStreetMap contributors (ODbL). Tiles by Protomaps.
