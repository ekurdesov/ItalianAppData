#!/usr/bin/env bash
# Render one slide deck into images an AI agent can look at.
#
# Usage (run from the repo root):
#   pipeline/scripts/render.sh "process/A1 Online L9-4.pdf" L9-4 [WORK_DIR]
#
# WORK_DIR defaults to pipeline/work. Output goes to WORK_DIR/img/KEY/:
#   pages/p-NN.jpg   one JPEG per slide at 72 dpi
#   text/pNN.txt     the PDF text layer of each page (often partial: slides are mostly images)
#   sheet-NN.jpg     contact sheets, 6 slides each (2 columns x 3 rows), every slide
#                    labelled with its page number in red at the top left
# The KEY folder is deleted and rebuilt on every run.
#
# Needs: poppler-utils (pdftoppm, pdfinfo, pdftotext) and ImageMagick (v6 "convert"/"montage"
# or v7 "magick").
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "usage: $0 PDF KEY [WORK_DIR]" >&2
  exit 2
fi
pdf="$1"; key="$2"; work="${3:-pipeline/work}"

if [ ! -f "$pdf" ]; then echo "no such PDF: $pdf" >&2; exit 1; fi
if ! [[ "$key" =~ ^L[0-9]+-[0-9]+b?$ ]]; then echo "bad deck key '$key' (expected like L9-4 or L4-4b)" >&2; exit 2; fi
for t in pdftoppm pdfinfo pdftotext; do
  command -v "$t" >/dev/null || { echo "missing $t: install poppler (brew install poppler / apt install poppler-utils)" >&2; exit 1; }
done
if command -v magick >/dev/null; then
  CONVERT=(magick); MONTAGE=(magick montage)
elif command -v convert >/dev/null && command -v montage >/dev/null; then
  CONVERT=(convert); MONTAGE=(montage)
else
  echo "missing ImageMagick (brew install imagemagick / apt install imagemagick)" >&2; exit 1
fi

# absolute paths, because we cd below
pdf="$(cd "$(dirname "$pdf")" && pwd)/$(basename "$pdf")"
mkdir -p "$work"
work="$(cd "$work" && pwd)"
out="$work/img/$key"

rm -rf "$out"
mkdir -p "$out/pages" "$out/text"
pdftoppm -r 72 -jpeg -jpegopt quality=80 "$pdf" "$out/pages/p" 2>/dev/null
n=$(pdfinfo "$pdf" 2>/dev/null | awk '/^Pages/{print $2}')
for i in $(seq 1 "$n"); do
  pdftotext -layout -f "$i" -l "$i" "$pdf" "$out/text/p$(printf %02d "$i").txt" 2>/dev/null || true
done

cd "$out/pages"
for f in p-*.jpg; do
  num=$(echo "$f" | sed 's/^p-0*\([0-9][0-9]*\)\.jpg$/\1/')
  "${CONVERT[@]}" "$f" -resize 800x450 -gravity northwest -fill red -undercolor white \
    -pointsize 28 -annotate +4+4 "$num" "../t-$(printf %03d "$num").jpg"
done
cd "$out"
"${MONTAGE[@]}" t-*.jpg -tile 2x3 -geometry 800x450+3+3 sheet-%02d.jpg
rm -f t-*.jpg
echo "$key: $n pages, $(ls sheet-*.jpg | wc -l | tr -d ' ') sheets -> $out"
