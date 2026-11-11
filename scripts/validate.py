#!/usr/bin/env python3
"""Safety checks for the catalog and the generated files. Exits non-zero on any problem."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ("id", "name", "developer", "category", "subtitle", "description", "repo", "license")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
ALLOWED_HOSTS = {"github.com", "apps.apple.com", "itunes.apple.com"}
ICON_HOST_SUFFIXES = (".mzstatic.com", "github.com")

errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def check_url(url: str | None, where: str, hosts=ALLOWED_HOSTS, suffixes=()) -> None:
    if url is None:
        return
    p = urlparse(url)
    if p.scheme != "https":
        err(f"{where}: URL must use https: {url}")
    elif p.hostname not in hosts and not any(p.hostname.endswith(s) for s in suffixes):
        err(f"{where}: host {p.hostname} is not on the allowlist")


def main() -> int:
    catalog = json.loads((ROOT / "data" / "catalog.json").read_text(encoding="utf-8"))
    cats = {c["id"] for c in catalog["categories"]}
    seen: set[str] = set()
    for app in catalog["apps"]:
        where = f"catalog:{app.get('id', '?')}"
        for key in REQUIRED:
            if not app.get(key):
                err(f"{where}: missing {key}")
        if not ID_RE.match(app.get("id", "")):
            err(f"{where}: id must be lowercase letters, digits and hyphens")
        if app.get("id") in seen:
            err(f"{where}: duplicate id")
        seen.add(app.get("id"))
        if app.get("category") not in cats:
            err(f"{where}: unknown category {app.get('category')}")
        if not REPO_RE.match(app.get("repo", "")):
            err(f"{where}: repo must look like owner/name")
        if app.get("ipa"):
            try:
                re.compile(app["ipa"]["assetPattern"])
            except (KeyError, re.error) as exc:
                err(f"{where}: bad ipa.assetPattern: {exc}")
        if not app.get("ipa") and not app.get("appStore"):
            err(f"{where}: needs at least an ipa or an appStore entry")

    apps_path = ROOT / "data" / "apps.json"
    if apps_path.exists():
        for app in json.loads(apps_path.read_text(encoding="utf-8"))["apps"]:
            where = f"apps.json:{app['id']}"
            rel = app.get("release")
            if rel:
                prefix = f"https://github.com/{app['repo']}/releases/download/"
                if not rel.get("downloadURL", "").startswith(prefix):
                    err(f"{where}: IPA must come from {prefix}")
                if not SHA_RE.match(rel.get("sha256", "")):
                    err(f"{where}: missing or malformed sha256")
                if not rel.get("bundleIdentifier"):
                    err(f"{where}: missing bundle identifier")
            info = app.get("appStoreInfo")
            if info:
                check_url(info.get("url"), where)
                check_url(info.get("icon"), where, hosts=set(), suffixes=ICON_HOST_SUFFIXES)

    source_path = ROOT / "altstore" / "source.json"
    if source_path.exists():
        source = json.loads(source_path.read_text(encoding="utf-8"))
        for app in source.get("apps", []):
            for v in app.get("versions", []):
                check_url(v.get("downloadURL"), f"source:{app.get('name')}", hosts={"github.com"})

    if errors:
        print("Validation failed:", *errors, sep="\n  ", file=sys.stderr)
        return 1
    print(f"OK: {len(catalog['apps'])} apps checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
