# Sybil Library registry

The source of truth for books carried by [library.sybilsolutions.ai](https://library.sybilsolutions.ai/), the Omarchy Library plugin, and other readers. Small registry records are reviewed by pull request; generated reader content is published as an immutable GitHub release asset and pinned by clients.

```
registry/
  books/<edition-id>.json     one edition: metadata, source pin, rights evidence, artifact digest
  groups.json                 shelves and order
  recommended.json            reading path
  artifacts.json              generated map of edition -> artifact files and digest
tools/
  check.py                    schema, pin, licence and artifact verification
  build_release.py            registry + content staging -> dist release
  importers/                  source converters kept for building new normalized editions
release.json                  current asset pin consumed by clients
dist/                         generated catalogue, model tail, manifest, docs
```

## Check and build

```bash
python3 tools/check.py
python3 -m unittest discover -s tests
python3 tools/build_release.py --content-dir .cache/content
python3 tools/check.py --release
```

`.cache/content` holds normalized reading files (`data/<edition>/all.json`, `meta.json`, `<book>.json`, `data/catalog.json`) and runtime artwork (`assets/covers`, `assets/books`, `assets/cover.jpg`). It is populated by unpacking the current `library-content.tar.gz` release asset or by running a converter from `tools/importers/` against a pinned source. Normalized texts and images are never committed to this repository.

## Release

`dist/` holds `manifest.json` (per-file and per-artifact checksums), `library.json`, `model-tail.js`, `catalog.json`, generated docs, and the packed `library-content.tar.gz`. Publish them to a new GitHub release tag, then record each asset's SHA-256 in `release.json`. Clients pin the release tag and manifest/asset digests in their `registry.lock.json`.
