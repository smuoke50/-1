#!/usr/bin/env python3
"""Build data/apps.json and altstore/source.json from data/catalog.json.

For every app it can:
  * read the project's GitHub repository info (license, stars, last push);
  * find the newest stable GitHub release that has an .ipa asset, is older than
    `minReleaseAgeDays`, and is hosted on that same repository's releases;
  * download the .ipa, compute its SHA-256, and read Info.plist (bundle id,
    version, minimum iOS, privacy permissions);
  * look the app up on the App Store (iTunes Search API) for the official link
    and icon.

Only the Python standard library is used. Run with --offline to rebuild the
output files from the catalog and the previous apps.json without network.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import plistlib
import re
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "catalog.json"
APPS_OUT = ROOT / "data" / "apps.json"
SOURCE_OUT = ROOT / "altstore" / "source.json"

UA = "marsa-store-sync"
INFO_PLIST_RE = re.compile(r"^Payload/[^/]+\.app/Info\.plist$")


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def http_json(url: str, github: bool = False):
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if github:
        headers["Accept"] = "application/vnd.github+json"
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def download(url: str, dest: Path, max_bytes: int) -> tuple[str, int]:
    """Stream a file to disk and return (sha256 hex, size)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    digest = hashlib.sha256()
    size = 0
    with urllib.request.urlopen(req, timeout=300) as resp, open(dest, "wb") as fh:
        while chunk := resp.read(1 << 20):
            size += len(chunk)
            if size > max_bytes:
                raise ValueError(f"file is larger than the {max_bytes} byte limit")
            digest.update(chunk)
            fh.write(chunk)
    return digest.hexdigest(), size


def read_info_plist(ipa: Path) -> dict:
    with zipfile.ZipFile(ipa) as zf:
        names = [n for n in zf.namelist() if INFO_PLIST_RE.match(n)]
        if len(names) != 1:
            raise ValueError("could not find a single Payload/*.app/Info.plist")
        info = plistlib.loads(zf.read(names[0]))
    privacy = {
        k: str(v)
        for k, v in sorted(info.items())
        if k.startswith("NS") and k.endswith("UsageDescription")
    }
    return {
        "bundleIdentifier": info.get("CFBundleIdentifier"),
        "version": str(info.get("CFBundleShortVersionString") or ""),
        "buildVersion": str(info.get("CFBundleVersion") or ""),
        "minOSVersion": info.get("MinimumOSVersion"),
        "privacy": privacy,
    }


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def repo_info(repo: str) -> dict:
    data = http_json(f"https://api.github.com/repos/{repo}", github=True)
    lic = (data.get("license") or {}).get("spdx_id")
    return {
        "license": lic if lic and lic != "NOASSERTION" else None,
        "stars": data.get("stargazers_count"),
        "pushedAt": data.get("pushed_at"),
        "archived": bool(data.get("archived")),
    }


def find_release(app: dict, store: dict, previous: dict | None) -> dict | None:
    repo = app["repo"]
    pattern = re.compile(app["ipa"]["assetPattern"], re.IGNORECASE)
    min_age = timedelta(days=store.get("minReleaseAgeDays", 0))
    now = datetime.now(timezone.utc)
    allowed_prefix = f"https://github.com/{repo}/releases/download/"

    releases = http_json(f"https://api.github.com/repos/{repo}/releases?per_page=15", github=True)
    for rel in releases:
        if rel.get("draft") or rel.get("prerelease") or not rel.get("published_at"):
            continue
        published = parse_time(rel["published_at"])
        if now - published < min_age:
            log(f"  {app['id']}: skipping {rel['tag_name']} (younger than the waiting period)")
            continue
        assets = [a for a in rel.get("assets", []) if pattern.search(a["name"])]
        if not assets:
            continue
        asset = assets[0]
        url = asset["browser_download_url"]
        if not url.startswith(allowed_prefix):
            log(f"  {app['id']}: refusing asset outside {allowed_prefix}")
            continue

        # Reuse the earlier hash when the exact same asset was already checked.
        if previous and previous.get("downloadURL") == url and previous.get("assetUpdatedAt") == asset.get("updated_at"):
            log(f"  {app['id']}: {rel['tag_name']} unchanged, reusing verified data")
            return previous

        with tempfile.TemporaryDirectory() as tmp:
            ipa_path = Path(tmp) / "app.ipa"
            log(f"  {app['id']}: downloading {asset['name']} ({asset['size']} bytes)")
            sha256, size = download(url, ipa_path, store.get("maxIpaBytes", 800_000_000))
            if size != asset["size"]:
                raise ValueError("downloaded size does not match the size GitHub reports")
            meta = read_info_plist(ipa_path)

        return {
            "tag": rel["tag_name"],
            "releaseURL": rel["html_url"],
            "date": rel["published_at"],
            "assetName": asset["name"],
            "assetUpdatedAt": asset.get("updated_at"),
            "downloadURL": url,
            "size": size,
            "sha256": sha256,
            "version": meta["version"] or rel["tag_name"].lstrip("v"),
            "buildVersion": meta["buildVersion"],
            "bundleIdentifier": meta["bundleIdentifier"],
            "minOSVersion": meta["minOSVersion"],
            "privacy": meta["privacy"],
            "notes": (rel.get("body") or "")[:1500],
        }
    return None


def app_store_lookup(app: dict) -> dict | None:
    match = app["appStore"]["match"].casefold()
    query = urllib.parse.urlencode({"term": app["appStore"]["match"], "entity": "software", "limit": 10})
    data = http_json(f"https://itunes.apple.com/search?{query}")
    for item in data.get("results", []):
        name = (item.get("trackName") or "").casefold()
        if name == match or name.startswith(match):
            return {
                "url": item.get("trackViewUrl"),
                "icon": item.get("artworkUrl512") or item.get("artworkUrl100"),
                "version": item.get("version"),
                "seller": item.get("sellerName"),
                "trackName": item.get("trackName"),
                "price": item.get("formattedPrice"),
            }
    return None


def build_source(store: dict, apps: list[dict]) -> dict:
    entries = []
    for app in apps:
        rel = app.get("release")
        if not rel or not rel.get("bundleIdentifier"):
            continue
        icon = (app.get("appStoreInfo") or {}).get("icon") or f"https://github.com/{app['repo'].split('/')[0]}.png"
        version = {
            "version": rel["version"],
            "buildVersion": rel.get("buildVersion") or rel["version"],
            "date": rel["date"],
            "localizedDescription": f"الإصدار {rel['tag']} من {app['repo']}. SHA-256: {rel['sha256']}",
            "downloadURL": rel["downloadURL"],
            "size": rel["size"],
        }
        if rel.get("minOSVersion"):
            version["minOSVersion"] = rel["minOSVersion"]
        entries.append({
            "name": app["name"],
            "bundleIdentifier": rel["bundleIdentifier"],
            "developerName": app["developer"],
            "subtitle": app["subtitle"],
            "localizedDescription": f"{app['description']}\n\nالكود المصدري: https://github.com/{app['repo']}\nالترخيص: {app['license']}",
            "iconURL": icon,
            "tintColor": store.get("tintColor", "#1F7A6D").lstrip("#"),
            "category": "utilities" if app["category"] == "tools" else ("games" if app["category"] in ("games", "emulators") else "other"),
            "versions": [version],
            "appPermissions": {"entitlements": [], "privacy": rel.get("privacy", {})},
        })
    return {
        "name": store["name"],
        "identifier": store["identifier"],
        "subtitle": store["subtitle"],
        "website": store["url"],
        "tintColor": store.get("tintColor", "#1F7A6D").lstrip("#"),
        "apps": entries,
        "news": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="do not use the network")
    args = parser.parse_args()

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    store = catalog["store"]
    previous = {}
    if APPS_OUT.exists():
        previous = {a["id"]: a for a in json.loads(APPS_OUT.read_text(encoding="utf-8")).get("apps", [])}

    out_apps = []
    failures = 0
    for app in catalog["apps"]:
        prev = previous.get(app["id"], {})
        entry = dict(app)
        entry["release"] = prev.get("release")
        entry["appStoreInfo"] = prev.get("appStoreInfo")
        entry["repoInfo"] = prev.get("repoInfo")
        if not args.offline:
            log(f"- {app['id']}")
            try:
                entry["repoInfo"] = repo_info(app["repo"])
                if entry["repoInfo"]["license"]:
                    entry["license"] = entry["repoInfo"]["license"]
            except Exception as exc:  # keep last known data on failure
                failures += 1
                log(f"  {app['id']}: repo info failed: {exc}")
            if app.get("ipa"):
                try:
                    entry["release"] = find_release(app, store, prev.get("release"))
                except Exception as exc:
                    failures += 1
                    log(f"  {app['id']}: release check failed, keeping previous data: {exc}")
            else:
                entry["release"] = None
            if app.get("appStore"):
                try:
                    entry["appStoreInfo"] = app_store_lookup(app) or prev.get("appStoreInfo")
                except Exception as exc:
                    failures += 1
                    log(f"  {app['id']}: App Store lookup failed: {exc}")
            else:
                entry["appStoreInfo"] = None
        out_apps.append(entry)

    generated = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    APPS_OUT.write_text(json.dumps({
        "generatedAt": None if args.offline and not previous else generated,
        "store": store,
        "categories": catalog["categories"],
        "apps": out_apps,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    SOURCE_OUT.parent.mkdir(parents=True, exist_ok=True)
    SOURCE_OUT.write_text(json.dumps(build_source(store, out_apps), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sideload = sum(1 for a in out_apps if a.get("release"))
    log(f"done: {len(out_apps)} apps, {sideload} with a verified IPA, {failures} lookup failures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
