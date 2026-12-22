# SPDX-FileCopyrightText: (C) 2026 openRuyi Project Contributors
# SPDX-License-Identifier: MulanPSL-2.0
"""Keep the Angular production build graph from Flink's original npm lock."""
import argparse
import json
from pathlib import Path

BUILD = {
    '@angular-devkit/core', '@angular/build', '@angular/cli',
    '@angular/compiler-cli', '@types/d3', '@types/node', 'less', 'typescript'
}


def closure(packages):
    pending = ['']
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        item = packages[name]
        need = set(item.get('dependencies', ()))
        if not name:
            need.update(BUILD)
        optional = set(item.get('optionalDependencies', ()))
        for peer in item.get('peerDependencies', ()):
            if not item.get('peerDependenciesMeta', {}).get(peer, {}).get('optional'):
                need.add(peer)
        for dep in sorted(need | optional):
            base = name
            while True:
                key = (base + '/' if base else '') + 'node_modules/' + dep
                if key in packages:
                    pending.append(key)
                    break
                if not base:
                    if dep in need:
                        raise ValueError(f'{name} has no locked dependency {dep}')
                    break
                base = base.rpartition('/node_modules/')[0]
    return seen


def select(folder):
    manifest = json.loads((folder / 'package.json').read_bytes())
    lock = json.loads((folder / 'package-lock.json').read_bytes())
    packages = lock['packages']
    root = packages['']
    if (lock['lockfileVersion'] != 3 or
            root['devDependencies'] != manifest['devDependencies'] or
            root['dependencies'] != manifest['dependencies']):
        raise ValueError('package.json and package-lock.json disagree')
    dev = {k: manifest['devDependencies'][k] for k in sorted(BUILD)}
    root['devDependencies'] = manifest['devDependencies'] = dev
    reachable = closure(packages)
    lock['packages'] = {k: v for k, v in packages.items() if k in reachable}
    return manifest, lock


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    package, pinned = select(args.folder)
    for file, data in [('package.json', package), ('package-lock.json', pinned)]:
        (args.folder / file).write_text(json.dumps(data, indent=2) + '\n')
