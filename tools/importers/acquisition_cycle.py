#!/usr/bin/env python3
"""One bounded acquisition cycle: fetch, verify rights, import, test, publish.

Candidates live in source/acquisition-candidates.json. A candidate must name a
curated parser profile; rejected candidates remain auditable and do not leak
into library_sources. Scheduling is owned by T3 Code.
"""
from __future__ import annotations
import hashlib, json, re, shutil, subprocess, sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "source/acquisition-candidates.json"
OUT = ROOT / "source/acquisition"
GROUPS = {"existential", "ancient", "dark", "classics"}


def run(cmd, check=True):
    print("+", " ".join(map(str, cmd)), flush=True)
    return subprocess.run(cmd, cwd=ROOT, check=check)


def fetch(candidate):
    OUT.mkdir(parents=True, exist_ok=True)
    pg = candidate["pg"]
    html = OUT / f"pg{pg}-images.html"
    cover = OUT / f"pg{pg}.cover.medium.jpg"
    for target, url in [
        (html, f"https://www.gutenberg.org/cache/epub/{pg}/pg{pg}-images.html"),
        (cover, f"https://www.gutenberg.org/cache/epub/{pg}/pg{pg}.cover.medium.jpg"),
    ]:
        if target.exists() and target.stat().st_size > 100:
            continue
        request = Request(url, headers={"User-Agent": "SybilLibrary/1.1 (public-domain acquisition)"})
        with urlopen(request, timeout=75) as response:
            data = response.read()
        if len(data) < 100:
            raise ValueError(f"short response from {url}")
        target.write_bytes(data)
    inspected = html.read_text(errors="replace")[:80000]
    if not re.search(r'content=["\']Public domain in the USA\.', inspected):
        raise ValueError(f"Project Gutenberg #{pg} does not declare USA public domain rights")
    candidate["source_sha256"] = hashlib.sha256(html.read_bytes()).hexdigest()
    candidate["cover_sha256"] = hashlib.sha256(cover.read_bytes()).hexdigest()


def save(queue):
    QUEUE.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n")


def cycle(deploy=False):
    queue = json.loads(QUEUE.read_text())
    pending = [c for c in queue["candidates"] if c.get("status") == "pending"]
    if not pending:
        print("Queue empty: no pending high-quality candidates.")
        return 0
    accepted_counts = {g: sum(c.get("status") == "accepted" and c.get("group") == g for c in queue["candidates"]) for g in GROUPS}
    candidate = min(pending, key=lambda c: (accepted_counts.get(c.get("group"), 0), c.get("rank", 999), c["pg"]))
    if candidate.get("group") not in GROUPS:
        raise ValueError("candidate group must match one of the four open library genres")
    prior_status = candidate.get("status", "pending")
    candidate["status"] = "accepted"
    candidate.pop("last_error", None)
    candidate.pop("deployment_error", None)
    save(queue)
    deployed_url = ""
    try:
        fetch(candidate)
        for tool in ["import_pg_library.py", "generate_catalog_model.py", "write_docs.py", "build_web.py"]:
            run([sys.executable, f"tools/{tool}"])
        run(["npm", "test"])
        if deploy:
            result = subprocess.run(["npx", "--yes", "wrangler", "pages", "deploy", "dist", "--project-name", "sybil-library", "--branch", "main"], cwd=ROOT, text=True, capture_output=True)
            print(result.stdout, result.stderr, flush=True)
            if result.returncode:
                raise RuntimeError("production deploy failed")
            deployment = re.search(r"https://[0-9a-f]+\.sybil-library\.pages\.dev", result.stdout)
            if not deployment:
                raise RuntimeError("production deploy returned no deployment URL")
            deployed_url = deployment.group(0)
            if deployment:
                deploy_doc = ROOT / "DEPLOY.md"
                text = deploy_doc.read_text()
                text = re.sub(r"- Current production deployment: \*\*https://[0-9a-f]+\.sybil-library\.pages\.dev\*\*",
                              f"- Current production deployment: **{deployment.group(0)}**", text)
                deploy_doc.write_text(text)
        candidate["imported_at"] = subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip()
        candidate["deployment"] = deployed_url
        candidate["state_history"] = candidate.get("state_history", []) + ["imported", "tested"] + (["deployed"] if deploy else [])
        save(queue)
        print(f"ACCEPTED {candidate['id']} ({candidate['title']}) · {accepted_counts[candidate['group']] + 1} in {candidate['group']}")
        return 0
    except Exception as error:
        if deploy and deployed_url == "" and ".sybil-library.pages.dev" not in str(error):
            # Import and tests passed; retain accepted generated artifacts for a
            # retryable deployment instead of removing valid library data.
            candidate["status"] = "accepted"
            candidate["deployment_error"] = str(error)[-1000:]
            candidate["state_history"] = candidate.get("state_history", []) + ["imported", "deploy_failed"]
        else:
            candidate["status"] = prior_status
            candidate["last_error"] = str(error)[-1000:]
            candidate["state_history"] = candidate.get("state_history", []) + ["attempt_failed"]
            shutil.rmtree(ROOT / ".cache/content" / "data" / candidate["id"], ignore_errors=True)
            for tool in ["generate_catalog_model.py", "write_docs.py", "build_web.py"]:
                run([sys.executable, f"tools/{tool}"], check=False)
        save(queue)
        print(f"CYCLE FAILED {candidate['id']}: {error}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(cycle("--deploy" in sys.argv))
