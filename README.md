# Apache Flink Dashboard npm inputs

This project prepares an offline npm cache for building the Apache Flink 2.4.0
Dashboard on Linux x86_64 and riscv64 with glibc. It contains no built Dashboard
and runs no package lifecycle scripts.

## Reproduce the source archive

Run `./build.sh` with Python 3.11 or newer, curl, tar and sha256sum.
The script accepts an existing `flink-2.4.0-src.tgz` in this directory and
reuses previously verified cache objects. Use `./build.sh --jobs 4` to reduce
download concurrency.

1. Check the release archive and both original npm manifests against their
   pinned SHA-256 values.
2. Keep all runtime dependencies and the Angular production tools. Follow
   dependencies, optional dependencies and required peers by their existing
   locations in the lock file. Test and lint tools are outside this graph.
3. Download the matching Linux cache entries from the npm registry, verify
   each original tarball against its lock file SHA-512 integrity, and retain
   the original archive bytes. No npm version resolution takes place.
4. Write the two filtered manifests and the cache content to a tar file with
   deterministic order, mode, ownership and timestamps. Verify the resulting
   checksum with `sha256sum -c flink-dashboard-npm-vendor-2.4.0.tar.sha256`.

The package archives include platform helpers such as esbuild. These are
build inputs. The precompiled native executables are not installed into Flink.
The original npm packages retain their upstream licenses. The preparation
scripts are licensed under MulanPSL-2.0.

## Build without the network

From the extracted Apache Flink source directory, with the generated tar
file in the parent directory, use the distribution's Node.js and npm.

```sh
tar -xf ../flink-dashboard-npm-vendor-2.4.0.tar
export npm_config_cache="$PWD/npm-cache"
export npm_config_offline=true npm_config_update_notifier=false
export NG_CLI_ANALYTICS=false NG_BUILD_MAX_WORKERS=4
cd flink-runtime-web/web-dashboard
cp "$npm_config_cache"/package*.json .
npm ci --offline --ignore-scripts --no-audit --no-fund
npm run build
test -s web/index.html
test -s web/3rdpartylicenses.txt
```

The upstream Maven resource declaration copies the resulting `web/` tree
into the Flink web runtime. The source release and npm lock are versioned
together. Recheck dependencies, CPU coverage, licensing and generated files
when updating the Flink release.
