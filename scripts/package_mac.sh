#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(uname -m)" = arm64
app="$PWD/artifacts/band_do.app"
codesign --verify --deep --strict "$app"
QT_QPA_PLATFORM=offscreen "$app/Contents/MacOS/band_do" --smoke-test
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
ditto "$app" "$stage/band_do.app"
ln -s /Applications "$stage/Applications"
cp README.md THIRD_PARTY_NOTICES.md CHANGELOG.md "$stage/"
cd artifacts
image=band_do-0.1.4-macOS-arm64.dmg
hdiutil create -ov -fs HFS+ -volname band_do -srcfolder "$stage" -format UDZO "$image"
hdiutil verify "$image"
shasum -a 256 band_do-*-macOS-arm64.dmg > SHA256SUMS
shasum -a 256 -c SHA256SUMS
