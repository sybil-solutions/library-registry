# Hourly acquisition runbook

Goal: add exactly one complete, well-written English book that is absent from
`https://library.sybilsolutions.ai/data/library.json`, adjacent to the current
shelves, and clearly reusable (public domain in the USA, CC0, or another
permissive licence). Never add a protected modern translation or a work whose
English rights are unclear.

## Selection

1. Read the live catalogue and local `registry/books/*.json`. Avoid duplicate
   editions and authors already covered where no strong gap remains.
2. Prefer Project Gutenberg eBooks whose page explicitly declares
   `Public domain in the USA` and whose English translation is old/public
   domain (for example Constance Garnett, Louise and Aylmer Maude, C. J.
   Hogarth, John Payne, F. Max Müller). Standard Ebooks (CC0 editorial work)
   is also acceptable when its source text is public domain.
3. Verify the source is complete (not excerpts), check translator/renewal
   status, and read several passages to confirm clear, idiomatic English.
4. Candidate shelves: Tolstoy/Dostoevsky/Chekhov/Gogol/Turgenev, Dante and
   medieval/classical philosophy, mystical/religious classics, Gothic/weird
   fiction, and public-domain novels.

## Import into registry repo (`~/Projects/library-registry`)

- Download PG HTML and medium cover into `/tmp/library-acq/`.
- Normalize into `.cache/content/data/<id>/{all.json,meta.json,<book>.json}`
  and `.cache/content/assets/covers/<id>.jpg`. Each reading row is
  `[part, paragraph, text, breaks, spans]`; keep every paragraph, poem line,
  section, preface and note, strip only Project Gutenberg wrapper/licence
  material. Reuse `tools/importers/html_reader.py` and
  `tools/importers/import_pg_library.py` helpers (`load_items`, `run_items`,
  `rows_for`, `write_edition`) but note those legacy modules resolve ROOT under
  `tools/`, so write normalized data explicitly to repo `.cache/content`.
- Add `registry/books/<id>.json` with required metadata, full rights basis,
  `sourcePin`, `rights.checked` date (UTC today), and cover path. Include
  translator and flag any copyright uncertainty.
- Compute `artifactSha256` with `tools/build_release.py:artifact_digest`, add
  matching `registry/artifacts.json` entry.
- Update `LICENSES.md`, `SOURCE-STATUS.md`, `README.md` counts, and
  `registry/candidates.json` record.
- Validate:
  `python3 tools/check.py`
  `python3 tools/build_release.py --content-dir .cache/content`
- Commit and push `main`.

## Publish registry release

- Pick next free tag (`registry-v2`, then `registry-v3`, ...).
- `gh release create registry-v3 dist/library-content.tar.gz dist/manifest.json dist/library.json dist/model-tail.js dist/catalog.json dist/LICENSES.md dist/SOURCE-STATUS.md --target <HEAD> --title registry-v3 --notes "..."`
- Update `release.json` (`version` + bytes/sha256 for those assets), run
  `python3 tools/check.py --release`, commit and push `main`.

## Sync site repo (`~/Projects/sybil-library`) and deploy

- Copy `release.json` assets/version into `registry.lock.json`.
- `npm run registry:sync && npm run build && npm test`
- Deploy with existing Cloudflare credentials:
  ```bash
  export CLOUDFLARE_API_KEY="$(secret-tool lookup service cloudflare)"
  export CLOUDFLARE_EMAIL='sherifcherfa@gmail.com'
  export WRANGLER_SEND_METRICS=false WRANGLER_HIDE_BANNER=true
  /home/sero/.npm/_npx/32026684e21afda6/node_modules/.bin/wrangler pages deploy dist \
    --project-name sybil-library --branch main --commit-dirty=true \
    --commit-message "Add <title> by <author>"
  ```
- Update `DEPLOY.md` with deployment URL/counts, commit and push.
- Verify live:
  `curl -sS https://library.sybilsolutions.ai/data/library.json`
  shows increased count and the new title with correct translator/licence;
  check `data/<id>/meta.json` and cover HTTP 200.

If no defensible public-domain candidate remains or rights/quality cannot be
verified, do not publish; report the checked candidates and skip that hour.
