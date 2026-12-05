#!/bin/zsh
# Assemble pages: src/*.html bodies + shared header/footer -> public/.
set -e
cd "${0:A:h}"
rm -rf public && mkdir -p public
for f in src/*.html; do
  name=${f:t}; key=${name%.html}
  title=$(sed -n 's/^<!-- title: \(.*\) -->$/\1/p' "$f")
  hdr=$(sed "s/{{TITLE}}/$title/g" _header.html)
  for k in index work research resume; do
    if [[ $k == $key ]]; then hdr=${hdr//\{\{NAV_$k\}\}/ aria-current=\"page\"}; else hdr=${hdr//\{\{NAV_$k\}\}/}; fi
  done
  body=$(grep -v '^<!-- title:' "$f")
  body=${body//<!-- include:hexmap -->/$(cat _hexmap.svg)}
  { print -r -- "$hdr"; print -r -- "$body"; cat _footer.html; } > "public/$name"
done
cp styles.css game.js favicon.svg favicon-32.png apple-touch-icon.png public/
cp -R files img public/
echo "built: $(ls public/*.html | wc -l | tr -d ' ') pages"
