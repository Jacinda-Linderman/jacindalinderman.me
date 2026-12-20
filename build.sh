#!/bin/zsh
# Assemble pages: src/*.html bodies + shared header/footer -> public/.
# Each src page starts with <!-- title: ... --> (required) and may add <!-- description: ... -->.
# Builds into a temp dir and swaps it in only when everything succeeded.
set -e
cd "${0:A:h}"
site=https://jacindalinderman.me
default_desc="Jacinda Linderman: Data Engineer at PolicyMap, building geospatial pipelines for housing, health and community development data."

out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
header=$(<_header.html)
ftr=$(<_footer.html); ftr=${ftr//\{\{YEAR\}\}/$(date +%Y)}   # footer year = build year

for f in src/*.html; do
  name=${f:t}; key=${name%.html}
  title=$(sed -n 's/^<!-- title: \(.*\) -->$/\1/p' "$f")
  desc=$(sed -n 's/^<!-- description: \(.*\) -->$/\1/p' "$f")
  [[ -n $title ]] || { print -u2 "build.sh: $f has no <!-- title: ... --> line"; exit 1; }
  [[ -n $desc ]] || desc=$default_desc
  case $key in
    index) canon="$site/" ;;
    404)   canon="$site/" ;;
    *)     canon="$site/$key" ;;
  esac
  [[ $key == 404 ]] && robots='<meta name="robots" content="noindex">' || robots=''
  # zsh substitution, not sed: titles may contain & / or \ safely
  hdr=${header//\{\{TITLE\}\}/$title}
  hdr=${hdr//\{\{DESC\}\}/$desc}
  hdr=${hdr//\{\{CANON\}\}/$canon}
  hdr=${hdr//\{\{ROBOTS\}\}/$robots}
  [[ $key == 404 ]] && hdr=${hdr//<link rel=\"canonical\" href=\"$canon\">/}   # no canonical on the 404 page
  for k in index work research resume; do
    if [[ $k == $key ]]; then hdr=${hdr//\{\{NAV_$k\}\}/ aria-current=\"page\"}; else hdr=${hdr//\{\{NAV_$k\}\}/}; fi
  done
  body=$(grep -Ev '^<!-- (title|description):' "$f" || true)
  body=${body//<!-- include:hexmap -->/$(cat _hexmap.svg)}
  { print -r -- "$hdr"; print -r -- "$body"; print -r -- "$ftr"; } > "$out/$name"
done

cp styles.css favicon.svg favicon-32.png apple-touch-icon.png _headers robots.txt sitemap.xml "$out"/
cp -R files img "$out"/
chmod 755 "$out"
rm -rf public && mv "$out" public
echo "built: $(print -l public/*.html | wc -l | tr -d ' ') pages"
