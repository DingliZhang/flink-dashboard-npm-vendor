#!/bin/bash
# SPDX-FileCopyrightText: (C) 2026 openRuyi Project Contributors
# SPDX-License-Identifier: MulanPSL-2.0
set -euo pipefail

version=2.4.0
source_file=flink-$version-src.tgz
archive=flink-dashboard-npm-vendor-$version.tar
sha=ca8c42a19284e10e85f2cc1db793fee776843a9b2ef3fe82ff85a5abf0abf42f
if [[ ! -f $source_file ]]; then
    curl --fail --location --proto '=https' --retry 3 --output "$source_file" \
        "https://archive.apache.org/dist/flink/flink-$version/$source_file"
fi
printf '%s  %s\n' "$sha" "$source_file" | sha256sum --check -
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
relative=flink-$version/flink-runtime-web/web-dashboard
tar -xzf "$source_file" -C "$tmp" "$relative/package.json" "$relative/package-lock.json"
python3 vendor.py "$tmp/$relative" --version "$version" --tar "$archive" "$@"
printf '%s  %s\n' 5c62a63aff65890ba899405b1b5f16d7ea4d99de3b381f5b7013cc0b3dd8cdaa "$archive" > "$archive.sha256"
sha256sum --check "$archive.sha256"
