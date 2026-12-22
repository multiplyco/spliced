#!/bin/sh
# Make a macOS app icon (.icns) from one of the brand's square app icons (spliced/web/brand/splice-appicon-*.svg).
#
#   mac/scripts/make-icon.sh spliced/web/brand/splice-appicon-ink.svg mac/Resources/AppIcon.icns
#
# The artwork sits on Apple's icon grid: the rounded square 824 of 1024 wide, centred a little high, with the soft
# shadow macOS icons have. Playwright's own Chromium draws it (headless, transparent background), or the browser CHROME
# names, never the installed Chrome by itself; sips makes each size, iconutil packs.
set -eu
svg=$1
out=$2
chrome=${CHROME:-}
if [ -z "$chrome" ]; then   # the newest one Playwright has here
  chrome=$(find "${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}" -maxdepth 3 -type f -name chrome-headless-shell 2>/dev/null | sort -V | tail -n 1)
fi
[ -f "$svg" ] || { echo "No such picture: $svg" >&2; exit 1; }
[ -x "$chrome" ] || { echo "No browser to draw with. Get Playwright's: uv run --with playwright python -m playwright install chromium (or set CHROME=<path to a Chrome-family browser>)" >&2; exit 1; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "$svg" "$work/art.svg"
cat > "$work/icon.html" <<'HTML'
<!doctype html><html><head><style>
html, body { margin: 0; width: 1024px; height: 1024px; background: transparent; overflow: hidden }
img { position: absolute; left: 100px; top: 92px; width: 824px; height: 824px;
      filter: drop-shadow(0 12px 14px rgba(0, 0, 0, .28)) drop-shadow(0 2px 3px rgba(0, 0, 0, .18)) }
</style></head><body><img src="art.svg"></body></html>
HTML
"$chrome" --headless=new --disable-gpu --hide-scrollbars --default-background-color=00000000 --use-mock-keychain --password-store=basic \
  --window-size=1024,1024 --screenshot="$work/icon_1024.png" "file://$work/icon.html" >/dev/null 2>&1

set_dir="$work/AppIcon.iconset"
mkdir "$set_dir"
for s in 16 32 128 256 512; do
  sips -z $s $s "$work/icon_1024.png" --out "$set_dir/icon_${s}x${s}.png" >/dev/null
  d=$((s * 2))
  sips -z $d $d "$work/icon_1024.png" --out "$set_dir/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$set_dir" -o "$out"
echo "Wrote $out"
