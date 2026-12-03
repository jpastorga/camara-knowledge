from __future__ import annotations
import io
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import quote
from .common import github_token, request, write_json
from .corpus import api_identity, digest, parse_openapi, select_releases

ORG = "camaraproject"
SHARED = {"Commonalities", "IdentityAndConsentManagement"}
EXCLUDED = {
    "node_modules",
    "vendor",
    ".git",
    ".github",
    "meeting-minutes",
    "minutes",
    "meetings",
}

# Explicit lineage decisions are backed by immutable upstream evidence. Unknown
# catalog discrepancies remain blockers rather than being silently discarded.
CATALOG_TRANSITIONS = {
    ("ConnectivityInsights", "application-profiles"): {
        "status": "moved",
        "targets": [("ApplicationProfiles", "application-profiles")],
        "evidence_url": "https://github.com/camaraproject/ApplicationProfiles/blob/30e1f1dfaa0298ef4c5a5fbe016cc036aba80e58/README.md#L22",
        "evidence": "Started: October 2024 (within ConnectivityInsights, own repository since March 2025)",
    },
    ("QualityOnDemand", "qos-profiles"): {
        "status": "moved",
        "targets": [("QoSProfiles", "qos-profiles")],
        "evidence_url": "https://github.com/camaraproject/QualityOnDemand/blob/6e21c48430b73bd3a3f381a864d204ac02f3e47f/README.md#L17",
        "evidence": "The qos-profiles API has been carved out into its own repository, QoSProfiles.",
    },
    ("QualityOnDemand", "qod-provisioning"): {
        "status": "renamed",
        "targets": [("QualityOnDemand", "qos-provisioning")],
        "evidence_url": "https://github.com/camaraproject/QualityOnDemand/blob/6e21c48430b73bd3a3f381a864d204ac02f3e47f/CHANGELOG.md#L114",
        "evidence": "The API got renamed to QoS Provisioning (from QoD Provisioning)",
    },
    ("NetworkAccessManagement", "network-access-management"): {
        "status": "split",
        "targets": [
            ("NetworkAccessManagement", "network-access-devices"),
            ("NetworkAccessManagement", "network-access-domains"),
        ],
        "evidence_url": "https://github.com/camaraproject/NetworkAccessManagement/blob/d086eae41bbea1daabe601453a45212165cb23a5/CHANGELOG/CHANGELOG-r3.md#L39",
        "evidence": "Carved out of the former network-access-management API (alpha, r2.1): network-access-devices and network-access-domains.",
    },
    ("WebRTC", "webrtc-events"): {
        "status": "renamed",
        "targets": [("WebRTC", "webrtc-events-subscriptions")],
        "evidence_url": "https://github.com/camaraproject/WebRTC/blob/94d2147d3aefdd12865aa05cfa6e2a6e2f8dd391/CHANGELOG/CHANGELOG-r3.md#L226",
        "evidence": "CloudEvent structure review and rename API to webrtc-events-subscriptions at PR #183",
    },
    ("DeviceMediaStreamingRate", "media-streaming-rate"): {
        "status": "renamed",
        "targets": [("DeviceMediaStreamingRate", "device-media-streaming-rate")],
        "evidence_url": "https://github.com/camaraproject/DeviceMediaStreamingRate/commit/dc695fb4e404b3acaf32443e58415ae9e0f75448",
        "evidence": "Rename API to device-media-streaming-rate; API definition file renamed to device-media-streaming-rate.yaml",
    },
}


# Both umbrella READMEs explicitly identify their successor repositories.
for old_repo, sha, successors in [
    (
        "DeviceStatus",
        "a628ed797be4915dab20288e4f11a5c60327ee03",
        {
            "connected-network-type": "ConnectedNetworkType",
            "connected-network-type-subscriptions": "ConnectedNetworkType",
            "device-reachability-status": "DeviceReachabilityStatus",
            "device-reachability-status-subscriptions": "DeviceReachabilityStatus",
            "device-roaming-status": "DeviceRoamingStatus",
            "device-roaming-status-subscriptions": "DeviceRoamingStatus",
        },
    ),
    (
        "KnowYourCustomer",
        "9ee657d2a579699674f52df73fa1dc1e39896170",
        {
            "kyc-age-verification": "KnowYourCustomerAgeVerification",
            "kyc-fill-in": "KnowYourCustomerFill-in",
            "kyc-match": "KnowYourCustomerMatch",
        },
    ),
]:
    for api, target in successors.items():
        CATALOG_TRANSITIONS[(old_repo, api)] = {
            "status": "moved",
            "targets": [(target, api)],
            "evidence_url": f"https://github.com/{ORG}/{old_repo}/blob/{sha}/README.md",
            "evidence": "After CAMARA Spring25 this repository was separated into individual repositories; use the new repositories for API development.",
        }


def repository_exclusion(repo, files=None):
    if repo.get("is_template"):
        return "GitHub repository metadata marks this as a reusable repository template"
    description = repo.get("description") or ""
    if re.search(r"provider implementation", description, re.I):
        return "Provider implementation; canonical API definitions are maintained in the API repository"
    if repo["name"] in {
        "APIBacklog",
        "Governance",
        "ReleaseManagement",
        "project-administration",
        "tooling",
        ".github",
        "camaraproject.github.io",
        "Marketing",
    }:
        return (
            description
            or "Project governance, backlog, administration or tooling rather than a current API repository"
        )
    readme = "\n".join(
        text for path, text in (files or {}).items() if path.lower() == "readme.md"
    )
    for expression in [
        r"not an actual API repository",
        r"a test fixture, not an API repository",
        r"only be used to test workflows",
        r"only used for maintenance of previous releases",
    ]:
        match = re.search(expression, readme, re.I)
        if match:
            return "README declares: " + match[0]
    return None


def candidate_spec_path(path):
    parts = path.lower().split("/")
    excluded = {
        "test",
        "tests",
        "fixtures",
        "examples",
        "samples",
        "supportingdocuments",
        "api_code",
        "3gpp",
        "node_modules",
        "vendor",
    }
    return not any(part in excluded or "template" in part for part in parts)


def reconcile_catalog(official, selections, active, repositories=None):
    found = {(s["repository"], s["api"]) for s in selections}
    missing = []
    resolved = []
    for repo, apis in official["apis"].items():
        if repo not in active or (
            repositories is not None and repo not in repositories
        ):
            continue
        for api in apis:
            if (repo, api) in found:
                continue
            decision = CATALOG_TRANSITIONS.get((repo, api))
            if decision and all(
                tuple(target) in found for target in decision["targets"]
            ):
                resolved.append({"repository": repo, "api": api, **decision})
            else:
                missing.append({"repository": repo, "api": api})
    return missing, resolved


class GitHub:
    def __init__(self, cache):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        token = github_token()
        self.headers = {"Accept": "application/vnd.github+json"}
        if token:
            self.headers["Authorization"] = "Bearer " + token

    def api(self, path):
        return request("https://api.github.com/" + path, headers=self.headers)

    def pages(self, path):
        result = []
        page = 1
        while True:
            values = self.api(
                path + ("&" if "?" in path else "?") + f"per_page=100&page={page}"
            )
            if not isinstance(values, list):
                raise ValueError("Unexpected GitHub list response")
            result.extend(values)
            if len(values) < 100:
                break
            page += 1
        return result

    def commit(self, repo, ref):
        return self.api(f"repos/{ORG}/{repo}/commits/{quote(ref, safe='')}")["sha"]

    def archive(self, repo, sha):
        cache = self.cache / f"{repo}-{sha}.json"
        if cache.exists():
            return json.loads(cache.read_text())
        raw = request(
            f"https://codeload.github.com/{ORG}/{repo}/tar.gz/{quote(sha, safe='')}",
            raw=True,
        )
        files = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            for member in archive:
                parts = member.name.split("/")[1:]
                if (
                    not member.isfile()
                    or not parts
                    or any(p.lower() in EXCLUDED for p in parts)
                ):
                    continue
                path = "/".join(parts)
                if member.size > 4_000_000 or not (
                    path.lower().endswith(
                        (".yaml", ".yml", ".json", ".md", ".markdown")
                    )
                    or path.rsplit("/", 1)[-1].upper().startswith(("LICENSE", "NOTICE"))
                ):
                    continue
                handle = archive.extractfile(member)
                if handle:
                    try:
                        files[path] = handle.read().decode("utf-8-sig")
                    except UnicodeDecodeError:
                        pass
        write_json(cache, files)
        return files

    def specs(self, repo, sha):
        specs = {}
        for path, text in self.archive(repo, sha).items():
            if not candidate_spec_path(path):
                continue
            spec = parse_openapi(path, text)
            if (
                spec
                and isinstance(spec.get("paths"), dict)
                and any(
                    isinstance(value, dict)
                    and any(
                        method in value
                        for method in (
                            "get",
                            "post",
                            "put",
                            "patch",
                            "delete",
                            "head",
                            "options",
                            "trace",
                        )
                    )
                    for value in spec["paths"].values()
                )
            ):
                api = api_identity(path, spec)
                priority = (0 if "API_definitions/" in path else 1, len(path), path)
                item = {
                    "api": api,
                    "path": path,
                    "version": str(spec["info"].get("version", "unknown")),
                    "priority": list(priority),
                }
                if api not in specs or tuple(item["priority"]) < tuple(
                    specs[api]["priority"]
                ):
                    specs[api] = item
        return specs

    def catalog(self):
        sha = self.commit("camaraproject.github.io", "main")
        html = self.archive("camaraproject.github.io", sha).get(
            "releases/portfolio.html"
        )
        if html is None:
            html = request(
                f"https://raw.githubusercontent.com/{ORG}/camaraproject.github.io/{sha}/releases/portfolio.html",
                raw=True,
            ).decode()
        match = re.search(r"const\s+RELEASE_DATA\s*=\s*", html)
        if not match:
            raise ValueError(
                "Official portfolio RELEASE_DATA not found; coverage cannot be asserted"
            )
        data, _ = json.JSONDecoder().raw_decode(html[match.end() :])
        apis = {}
        for release in data.get("releases", []):
            for api in release.get("apis", []):
                if api.get("published", True):
                    apis.setdefault(release["repository"], set()).add(api["api_name"])
        return {
            "sha": sha,
            "url": f"https://github.com/{ORG}/camaraproject.github.io/blob/{sha}/releases/portfolio.html",
            "apis": {k: sorted(v) for k, v in apis.items()},
        }


def technical_markdown(path):
    lower = path.lower()
    name = lower.rsplit("/", 1)[-1]
    return (
        lower.endswith((".md", ".markdown"))
        and not any(
            x in lower
            for x in (
                "meeting",
                "minutes",
                "governance",
                "maintainers",
                "codeowners",
                "code_of_conduct",
                "contributing",
                "changelog",
                "api-backlog",
            )
        )
        and (
            name in ("readme.md", "readme.markdown")
            or lower.startswith(("documentation/", "docs/"))
        )
    )


def compatibility(files):
    references = []
    for path, text in files.items():
        if path.lower().endswith((".md", ".yaml", ".yml", ".json")):
            for match in re.finditer(
                r"https://github\.com/camaraproject/(Commonalities|IdentityAndConsentManagement)/(?:blob|tree|releases/tag)/([^/\s)#?]+)",
                text,
            ):
                row = {"repository": match[1], "ref": match[2], "declared_in": path}
                if row not in references:
                    references.append(row)
    return references


def discover(output, *, repositories=None):
    output = Path(output)
    gh = GitHub(output.parent / "cache")
    all_repos = gh.pages(f"orgs/{ORG}/repos?type=public&sort=full_name")
    official = gh.catalog()
    inventory = []
    documents = []
    errors = []
    selection = []
    needed_shared = []
    targets = [
        r
        for r in all_repos
        if repositories is None or r["name"] in repositories or r["name"] in SHARED
    ]
    for repo in targets:
        name = repo["name"]
        base = {
            "name": name,
            "license": (repo.get("license") or {}).get("spdx_id"),
            "archived": repo.get("archived", False),
            "description": repo.get("description"),
            "topics": repo.get("topics", []),
        }
        if repo.get("archived") or repo.get("fork"):
            inventory.append(
                {**base, "status": "archived" if repo.get("archived") else "fork"}
            )
            continue
        try:
            reason = repository_exclusion(repo)
            if reason:
                inventory.append({**base, "status": "excluded", "reason": reason})
                continue
            print("Inspecting", name, flush=True)
            sha = gh.commit(name, repo["default_branch"])
            files = gh.archive(name, sha)
            reason = repository_exclusion(repo, files)
            if reason:
                inventory.append(
                    {
                        **base,
                        "status": "excluded",
                        "sha": sha,
                        "reason": reason,
                        "evidence_url": f"https://github.com/{ORG}/{name}/blob/{sha}/README.md",
                    }
                )
                continue
            current = gh.specs(name, sha)
            for (old_repo, old_api), transition in CATALOG_TRANSITIONS.items():
                for target_repo, target_api in transition["targets"]:
                    if (
                        transition["status"] == "renamed"
                        and target_repo == name
                        and old_repo == name
                        and target_api in current
                    ):
                        current[target_api].setdefault("aliases", []).append(old_api)
            if not current and name not in SHARED:
                inventory.append({**base, "status": "not_api", "sha": sha})
                continue
            releases = sorted(
                [
                    r
                    for r in gh.pages(f"repos/{ORG}/{name}/releases")
                    if not r.get("draft")
                ],
                key=lambda r: r.get("published_at") or r.get("created_at", ""),
                reverse=True,
            )
            scans = []
            for release in releases:
                release_sha = gh.commit(name, release["tag_name"])
                value = {**release, "sha": release_sha}
                specs = gh.specs(name, release_sha)
                scans.append((value, specs))
                if name in SHARED:
                    if not release.get("prerelease"):
                        break
                elif all(
                    api in select_releases(current, scans)
                    and not select_releases(current, scans)[api][0].get("prerelease")
                    for api in current
                ):
                    break
            chosen = select_releases(current, scans)
            for api, item in current.items():
                if api not in chosen:
                    chosen[api] = (
                        {"sha": sha, "tag_name": None, "prerelease": True},
                        item,
                    )
            if name in SHARED:
                stable = next((r for r, _ in scans if not r.get("prerelease")), None)
                if stable is None and releases:
                    stable = next((r for r, _ in scans), None)
                chosen = {
                    name: (
                        stable or {"sha": sha, "tag_name": None, "prerelease": True},
                        {
                            "api": name,
                            "version": str(
                                (stable or {}).get("tag_name") or "unreleased"
                            ),
                            "path": None,
                        },
                    )
                }
            used = set()
            for api, (release, item) in chosen.items():
                ref = release["sha"]
                files = gh.archive(name, ref)
                is_experimental = (
                    bool(release.get("prerelease"))
                    or not release.get("tag_name")
                    or bool(
                        re.search(r"(?i)(?:alpha|beta|rc|wip|dev)", item["version"])
                    )
                )
                selection.append(
                    {
                        "repository": name,
                        "api": api,
                        "version": item["version"],
                        "sha": ref,
                        "tag": release.get("tag_name"),
                        "experimental": is_experimental,
                        "source_api": item["api"],
                        "aliases": current.get(api, {}).get("aliases", []),
                    }
                )
                declared = compatibility(files)
                needed_shared.extend(declared)
                include = [item["path"]] if item.get("path") else []
                include += [p for p in files if technical_markdown(p)]
                for path in include:
                    key = (name, ref, path)
                    if key in used:
                        continue
                    used.add(key)
                    text = files[path]
                    is_spec = path == item.get("path")
                    documents.append(
                        {
                            "repository": name,
                            "api": api if is_spec or name in SHARED else name,
                            "version": item["version"]
                            if is_spec or name in SHARED
                            else str(release.get("tag_name") or "unreleased"),
                            "path": path,
                            "sha": ref,
                            "tag": release.get("tag_name"),
                            "license": base["license"],
                            "hash": digest(text),
                            "source_url": f"https://github.com/{ORG}/{name}/blob/{ref}/{quote(path, safe='/')}",
                            "experimental": is_experimental,
                            "kind": "openapi" if is_spec else "markdown",
                            "compatibility": declared,
                            "cache": str(
                                (gh.cache / f"{name}-{ref}.json").relative_to(
                                    output.parent
                                )
                            ),
                        }
                    )
            inventory.append(
                {**base, "status": "included", "sha": sha, "apis": sorted(chosen)}
            )
        except Exception as exc:
            inventory.append({**base, "status": "error"})
            errors.append({"repository": name, "error": str(exc)})
    seen_shared = {
        (d["repository"], d["tag"]) for d in documents if d["repository"] in SHARED
    }
    for needed in needed_shared:
        key = (needed["repository"], needed["ref"])
        if key in seen_shared:
            continue
        seen_shared.add(key)
        try:
            repo, ref = key
            sha = gh.commit(repo, ref)
            files = gh.archive(repo, sha)
            license_id = next(
                (r["license"] for r in inventory if r["name"] == repo), None
            )
            for path, text in files.items():
                if technical_markdown(path):
                    documents.append(
                        {
                            "repository": repo,
                            "api": repo,
                            "version": ref,
                            "path": path,
                            "sha": sha,
                            "tag": ref,
                            "license": license_id,
                            "hash": digest(text),
                            "source_url": f"https://github.com/{ORG}/{repo}/blob/{sha}/{quote(path, safe='/')}",
                            "experimental": False,
                            "kind": "markdown",
                            "compatibility": [needed],
                            "cache": str(
                                (gh.cache / f"{repo}-{sha}.json").relative_to(
                                    output.parent
                                )
                            ),
                        }
                    )
        except Exception as exc:
            errors.append({"repository": key[0], "ref": key[1], "error": str(exc)})
    active = {
        r["name"] for r in all_repos if not r.get("archived") and not r.get("fork")
    }
    missing, resolved = reconcile_catalog(official, selection, active, repositories)
    exclusions = [
        {
            "repository": r["name"],
            "reason": r.get("reason"),
            "evidence_url": r.get("evidence_url"),
        }
        for r in inventory
        if r["status"] == "excluded"
    ]
    manifest = {
        "schema_version": 1,
        "organization": ORG,
        "scope": "all" if repositories is None else "subset",
        "repository_count": len(all_repos),
        "catalog": official,
        "inventory": inventory,
        "selections": selection,
        "documents": documents,
        "coverage": {
            "errors": errors,
            "missing_catalog_apis": missing,
            "catalog_transitions": resolved,
            "excluded_repositories": exclusions,
            "complete": not errors and not missing and repositories is None,
            "included_repositories": sum(r["status"] == "included" for r in inventory),
            "api_count": len(selection),
        },
    }
    write_json(output, manifest)
    return manifest
