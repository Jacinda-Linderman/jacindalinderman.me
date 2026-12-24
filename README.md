# jacindalinderman.me

Personal site of Jacinda Linderman, geospatial data engineer. Live at **https://jacindalinderman.me**.

Plain HTML and CSS. No framework, no cookies, no external fonts. Hosted on Cloudflare (Workers static assets). Visit counts come from Cloudflare Web Analytics, which is cookieless and switched on in the Cloudflare dashboard, not in this code.

## The map game

**Off the site for now.** The code stays in the repo (`game.js`, `_hexmap.svg`, `data-src/hexmap.py`, and its styles in `game.css`), but the home page no longer includes it and `build.sh` ships neither `game.js` nor `game.css`. The tag `hexmap-game` marks the last version with it live; to bring it back, restore the hero markup in `src/index.html` from that tag append `game.css` to `styles.css`, and add `game.js` back to the `cp` line in `build.sh` (and allow it in the `_headers` CSP if it needs anything beyond `'self'`).

The map is Philadelphia drawn as hexes, generated from Census TIGER boundaries:

- Land hexes are hex centres inside Philadelphia County. The Schuylkill and Delaware are traced along their banks and thinned to a single chain of hexes with a shortest-path search.
- Your "Data Analyst" unit starts in Center City. Click or tap a hex to march there by the fastest route: 1 tile a turn on foot, 3 on a highway (I-95, I-76, I-676, Roosevelt Blvd), 4 on the subway (Broad Street and Market-Frankford lines).
- Entering a neighborhood captures it, claims every tile within two hexes, and collects its yield (+5 Beer in Fishtown, +3 Joy in South Philly…).
- Take all 17 for a domination victory.

`data-src/hexmap.py` builds the map (`_hexmap.svg`); `game.js` runs the game.

## Layout

```
src/          page bodies (index, work, pipeline case study, research, resume, 404)
_header.html  shared header / sidebar
_footer.html  shared footer ({{YEAR}} is filled in at build time)
styles.css    all styles (light and dark, desktop sidebar / mobile top bar, print)
_headers      response headers for Cloudflare (security + caching)
robots.txt, sitemap.xml
game.js, game.css  the map game (parked, not shipped)
files/        PDFs: resume, papers, slides
img/          photo (jacinda.webp on the site; jacinda.jpg is the source) and og.png, the link-preview card
data-src/     map generator, og-card.html (source of og.png), capstone index script (unpublished)
build.sh      assembles everything into public/
```

## Build and deploy

```sh
./build.sh                 # -> public/ (builds in a temp dir, swaps in only on success)
npx wrangler dev --port 8766           # preview at http://localhost:8766, same routing and headers as production
npx wrangler deploy        # publish (needs Cloudflare access)
```

The resume PDF comes from `drafts/resume/site-resume.docx` (gitignored, local only). Edit the docx, then run `drafts/resume/make-pdf.sh`: it converts with LibreOffice using the bundled Lato fonts, strips the PDF metadata, and writes `files/Jacinda_Linderman_Resume.pdf` only if the result is one page, all Lato, with clean metadata and no phone number.

Links are extensionless (`/work`, not `/work.html`) because Cloudflare serves the clean URL and redirects the `.html` one, so a plain static server won't follow them; use `wrangler dev` to preview.

### Adding a page

Create `src/<name>.html` starting with `<!-- title: Page · Jacinda Linderman -->` (required; the build stops without it) and optionally `<!-- description: ... -->` (150–160 characters; otherwise a default is used). Add it to `sitemap.xml`. The build fills in the title, description, canonical URL and footer year.

### Headers, robots and sitemap

`_headers` sets the security headers (CSP, HSTS, nosniff, referrer and permissions policies) and cache lifetimes; the CSP allows the Cloudflare Web Analytics beacon. Inline `style=""` attributes and inline scripts are blocked by it, so use classes in `styles.css`. `robots.txt` and `sitemap.xml` are copied as they are.

Regenerating the link-preview card (`img/og.png`, 1200×630) after a title or role change:

```sh
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --hide-scrollbars \
  --window-size=1200,630 --screenshot=img/og.png "file://$PWD/data-src/og-card.html"
```

Regenerating the map needs Python with geopandas:

```sh
uvx --with geopandas --with pyogrio --with pyproj python -I data-src/hexmap.py
```

## Content

Writing, papers and slides are © their authors. The code is free to borrow.
