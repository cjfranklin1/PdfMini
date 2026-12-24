#!/bin/bash
set -euo pipefail
T=$(cd "$(dirname "$0")" && pwd)
cp "$T/main.mjs" gen/main.mjs
cd gen
./node_modules/.bin/esbuild main.mjs --bundle --platform=node --target=node24 --format=esm --legal-comments=inline --banner:js="import {createRequire as makeRequire} from 'node:module'; const require=makeRequire(import.meta.url);" --metafile=../meta.json --outfile=../out/main.mjs
cp node_modules/@embedpdf/pdfium/dist/pdfium.wasm ../out/
