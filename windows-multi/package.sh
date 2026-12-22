#!/usr/bin/env bash
set -euo pipefail
base=$(realpath "$1")
here=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "$2")
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
echo "4c2ecc747cf7b2d46e78851beabc656cbed5f6d3452d773a84af02eca6be3dd7  $base" | sha256sum -c
for pkg in nsis_3.11-1_amd64.deb nsis-common_3.11-1_all.deb; do
  curl -fsSL --retry 3 "https://deb.debian.org/debian/pool/main/n/nsis/$pkg" -o "$pkg"
done
sha256sum -c <<'HASH'
103a3284c1a5356efa0aba90fdfc391c3cde8e7df8726377cef0f98471584047  nsis-common_3.11-1_all.deb
e6eb6ffb70f0df09e95dedb2d2cf55ad3c2679f7c2ae357d0c00cc4c83178690  nsis_3.11-1_amd64.deb
HASH
for pkg in *.deb; do dpkg-deb -x "$pkg" tools; done
7z x -oapp "$base" >/dev/null
rm -f app/Uninstall.exe
npm install --ignore-scripts --no-audit --no-fund @electron/asar@4.3.4
node_modules/.bin/asar extract app/resources/app.asar full
(cd full && git apply --whitespace=nowarn "$here/windows.patch")
for js in full/out/{rank,link}.cjs full/renderer/assets/{engine-*,NetworkPage}.js; do node --check "$js"; done
node_modules/.bin/asar pack full app/resources/app.asar --unpack '*.node'
echo '97d7a02cb71c639706a7a71e891c1077f4017d1b72186ee9d05c3e8d13d1b002  app/resources/app.asar' | sha256sum -c
cp "$here"/{remove.nsh,setup.nsi,times.json} .
python3 - <<'PY'
import json,os,pathlib
root=pathlib.Path('app')
times=json.load(open('times.json'))
assert set(times)=={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
for name,t in times.items(): os.utime(root/name,(t,t))
PY
TZ=Asia/Seoul NSISDIR=$PWD/tools/usr/share/nsis tools/usr/bin/makensis -V2 setup.nsi
mv BitChord-Link*.exe "$out"
