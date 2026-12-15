# jacindalinderman.me

Personal site of Jacinda Linderman, geospatial data analyst and data engineer. Live at **https://jacindalinderman.me**.

Plain HTML and CSS with a little JavaScript. No framework, no trackers, no external fonts. Hosted on Cloudflare (Workers static assets).

## The map game

**Off the site for now.** The code stays in the repo (`game.js`, `_hexmap.svg`, `data-src/hexmap.py`, the `.hexmap` styles), but the home page no longer includes it and `build.sh` doesn't ship `game.js`. The tag `hexmap-game` marks the last version with it live; to bring it back, restore the hero markup in `src/index.html` from that tag and add `game.js` back to the `cp` line in `build.sh`.

The map is Philadelphia drawn as hexes, generated from Census TIGER boundaries:

- Land hexes are hex centres inside Philadelphia County. The Schuylkill and Delaware are traced along their banks and thinned to a single chain of hexes with a shortest-path search.
- Your "Data Analyst" unit starts in Center City. Click or tap a hex to march there by the fastest route: 1 tile a turn on foot, 3 on a highway (I-95, I-76, I-676, Roosevelt Blvd), 4 on the subway (Broad Street and Market-Frankford lines).
- Entering a neighborhood captures it, claims every tile within two hexes, and collects its yield (+5 Beer in Fishtown, +3 Joy in South Philly…).
- Take all 17 for a domination victory.

`data-src/hexmap.py` builds the map (`_hexmap.svg`); `game.js` runs the game.

## Layout

```
src/          page bodies (index, work, research, resume, 404)
_header.html  shared header / sidebar
_footer.html  shared footer
styles.css    all styles (light and dark, desktop sidebar / mobile top bar)
game.js       the map game (parked, not shipped)
files/        PDFs: resume, papers, slides
data-src/     scripts that generate the map (and, in progress, the capstone data page)
build.sh      assembles everything into public/
```

## Build and deploy

```sh
./build.sh                 # -> public/
python3 -m http.server -d public 8765   # preview
npx wrangler deploy        # publish (needs Cloudflare access)
```

Regenerating the map needs Python with geopandas:

```sh
uvx --with geopandas --with pyogrio --with pyproj python -I data-src/hexmap.py
```

## Content

Writing, papers and slides are © their authors. The code is free to borrow.
