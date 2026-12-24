#!/bin/bash
# Run from WSL with Node 24/npm, Python 3, curl, tar and GNU patch. Empty output only.
set -euo pipefail
T=$(cd "$(dirname "$0")" && pwd)
target=$(realpath -m "${1:?new output directory}")
[[ ! -e $target && ! -L $target ]]
W=$(mktemp -d "${TMPDIR:?}/pdfmini-build.XXXXXX")
trap 'rm -rf -- "$W"' EXIT
cd "$W"; mkdir gen
get(){ curl -fsSL --max-time 100 "$1" -o "$2"; printf '%s  %s\n' "$3" "$2" | sha256sum -c -; }
get https://codeload.github.com/genspark-ai/genoffice/tar.gz/bf8a650e9d46bd5562eb4cf93fc1e3df5ff81751 gen.tar.gz 8cd0dc7426631f06b1d0f3fefe3c1af393d46acce35434f26c61402cb6572e21
get https://nodejs.org/dist/v24.18.0/node-v24.18.0-win-x64.zip node.zip 0ae68406b42d7725661da979b1403ec9926da205c6770827f33aac9d8f26e821
get https://raw.githubusercontent.com/nodable/val-parsers/main/LICENSE entities.license 750cb3fb6362804957ef52caaf9b5c824015be44d494637330d7cd8834d31d40
tar xzf gen.tar.gz -C gen --strip-components=1 --wildcards '*/package-lock.json' '*/packages/*/package.json' '*/LICENSE' '*/NOTICE' '*/LICENSE-*.txt'
python3 "$T/setup-gen.py"
cp "$T/gen-benchmark-lock.json" gen/package-lock.json
printf '%s\n' '9a0c89c7ff7a33bd5151f23f601add7210aca738ff36c30edf18d97c368ff35d  gen/package-lock.json' | sha256sum -c -
for p in footer columns table short-footer grid; do patch --fuzz=0 -d gen -p1 < "$T/$p.patch"; done
(cd gen && npm_config_offline=false timeout 100 npm ci --cache="$W/npm" --registry=https://registry.npmjs.org --ignore-scripts --no-fund --no-audit --fetch-retries=1)
bash "$T/bundle.sh"
python3 "$T/package.py"
mkdir "$target"; cp -r out/. "$target/"
