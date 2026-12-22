#!/usr/bin/python3
# SPDX-FileCopyrightText: (C) 2026 Institute of Software, Chinese Academy of Sciences (ISCAS)
# SPDX-FileCopyrightText: (C) 2026 openRuyi Project Contributors
#
# SPDX-License-Identifier: MulanPSL-2.0
"""Prepare npm's offline content cache from a locked Flink web dashboard.

Run on a networked preparation host outside rpmbuild.  This utility
downloads original, integrity-checked package archives without executing npm
or any package scripts.  The tar contains the production manifests and the
cache objects for Linux x64 and riscv64 on glibc.
"""
from production import select

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import time
import urllib.parse
import urllib.request


def entry(raw):
    algorithm, encoded = raw['integrity'].split('-', 1)
    if algorithm != 'sha512':
        raise ValueError(f"Unsupported SRI hash {algorithm}")
    digest = base64.b64decode(encoded, validate=True).hex()
    if len(digest) != 2 * hashlib.new(algorithm).digest_size:
        raise ValueError(f"Invalid hash {digest}")
    location = urllib.parse.urlsplit(raw['resolved'])
    if (location.scheme != 'https' or location.netloc != 'registry.npmjs.org' or
            location.query or location.fragment):
        raise ValueError(f"Unexpected registry {location.netloc}")
    source = f"https://registry.npmjs.org{location.path}"
    name = Path('_cacache/content-v2', algorithm, digest[:2], digest[2:4], digest[4:])
    return name, (source, raw['resolved'], algorithm, digest)


def validate(data, algorithm, digest):
    if hashlib.new(algorithm, data).hexdigest() != digest:
        raise ValueError(f"Package failed integrity check for {digest}")


def retrieve(item):
    path, (source, mirror, algorithm, digest) = item
    if path.is_file():
        validate(path.read_bytes(), algorithm, digest)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    for url in (source, source, mirror):
        try:
            with urllib.request.urlopen(url, timeout=60) as stream:
                if not stream.geturl().startswith('https://'):
                    raise ValueError(f"Insecure redirect for {url}")
                archive = stream.read()
            validate(archive, algorithm, digest)
            break
        except (OSError, ValueError) as exc:
            reason = exc
            time.sleep(1)
    else:
        raise RuntimeError(f"Unable to obtain {source}") from reason
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(archive)
    temporary = Path(out.name)
    temporary.chmod(0o644)
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dashboard', type=Path,
                        help='path to flink-runtime-web/web-dashboard')
    parser.add_argument('--version', default='2.4.0')
    parser.add_argument('--cache', type=Path, default=Path('npm-cache'))
    parser.add_argument('--tar', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=8)
    args = parser.parse_args()
    if args.version != '2.4.0':
        raise ValueError('Review new Flink lock and architecture requirements first')
    for f, digest in {
        'package.json': '2efbadfe1c522252c3e9b345464e640089ad124f89ee90205d90f972f00bc1d1',
        'package-lock.json': '1f6fb6aeaf93f3ca95a374a314e130b4669ffc071c1dd5d26f5c230e2d380655',
    }.items():
        validate((args.dashboard / f).read_bytes(), 'sha256', digest)
    package, lock = select(args.dashboard)
    registry = {}
    for name, item in lock['packages'].items():
        if not name:
            continue
        if ('linux' not in item.get('os', ['linux']) or
                'glibc' not in item.get('libc', ['glibc']) or
                not {'x64', 'riscv64'}.intersection(item.get('cpu', ['x64']))):
            continue
        path, source = entry(item)
        registry[path] = source
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for _ in pool.map(retrieve, ((args.cache / k, v) for k, v in registry.items())):
            pass
    print(f"Verified {len(registry)} distinct archives from {args.dashboard}")
    with tarfile.open(args.tar, 'w', format=tarfile.GNU_FORMAT) as archive:
        for filename, content in [('package.json', package), ('package-lock.json', lock)]:
            data = (json.dumps(content, indent=2) + '\n').encode()
            item = tarfile.TarInfo('npm-cache/' + filename)
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))
        for name in sorted(registry):
            item = tarfile.TarInfo('npm-cache/' + str(name))
            path = args.cache / name
            item.size = path.stat().st_size
            with path.open('rb') as source:
                archive.addfile(item, source)
    with args.tar.open('rb') as source:
        checksum = hashlib.file_digest(source, 'sha256').hexdigest()
    print(f"{checksum}  {args.tar}")


if __name__ == '__main__':
    main()
