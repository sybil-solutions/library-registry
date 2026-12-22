# Contributing a book

One book per pull request. Keep generated files (`dist/`, `registry/artifacts.json`) out unless the maintainer asks for a release.

1. **Check rights.** The edition must be complete, reusable in the named jurisdiction, and include no protected modern translation. Record the basis in `rights`.
2. **Pin the source.** Add `registry/books/<edition-id>.json` with `sourcePin.kind`, URL, revision or SHA-256, and translator/source metadata. See `schema.json` and any existing file such as `registry/books/scarlet-letter.json`.
3. **Prepare normalized content.** Run the relevant helper under `tools/importers/` against the pinned source into `.cache/content`, or unpack a current release into `.cache/content`. The cache needs `data/<edition-id>/{all.json,meta.json,<book>.json}` and the cover under `assets/covers/`.
4. **Validate.** Compute `artifactSha256` using `tools/build_release.py`, update `registry/artifacts.json`, then run:

   ```bash
   python3 tools/check.py
   python3 tools/build_release.py --content-dir .cache/content
   python3 tools/check.py --release
   python3 -m unittest discover -s tests
   ```

5. **Open the PR.** State the source pin, rights evidence, and validation output. Generated releases are built by maintainers with `.github/workflows/publish.yml`.

Use an issue template to suggest a book without preparing files.
