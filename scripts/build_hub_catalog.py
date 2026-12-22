"""Build live Hub catalogs from rule files and their latest Git commits."""

import hashlib
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
NOW = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
NAME = re.compile(r"^\s*name\s*=\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
ICON = re.compile(r"^\s*icon-light\s*=\s*([A-Za-z0-9+/=]+)\s*$", re.MULTILINE | re.IGNORECASE)
HOSTNAME = re.compile(r"^[ \t]*hostname[ \t]*=[ \t]*([^\r\n]*)", re.MULTILINE | re.IGNORECASE)
COMMUNITY_ID = re.compile(r"^[a-z0-9]+(?:[.-][a-z0-9]+)*$")


def validate_community_catalog(path):
    catalog = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(catalog, dict) or set(catalog) != {"version", "plugins"} or type(catalog["version"]) is not int or catalog["version"] != 1 or not isinstance(catalog["plugins"], list):
        raise ValueError("Community catalog must have version 1 and a plugins array")
    ids = set()
    fields = {"id", "name", "author", "homepage", "description", "url"}
    allowed_fields = fields | {"icon"}
    for entry in catalog["plugins"]:
        if (
            not isinstance(entry, dict)
            or not fields <= entry.keys() <= allowed_fields
            or any(not isinstance(value, str) or not value or value != value.strip() for value in entry.values())
        ):
            raise ValueError("Community plugin must have six required string fields and may have an icon URL")
        if not COMMUNITY_ID.fullmatch(entry["id"]) or entry["id"] in ids:
            raise ValueError(f"Invalid or duplicate community plugin id: {entry['id']}")
        ids.add(entry["id"])
        for field in ("homepage", "url", "icon"):
            if field not in entry:
                continue
            try:
                parsed = urlsplit(entry[field])
                valid = (parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password and not parsed.fragment and not any(char.isspace() or ord(char) < 32 for char in entry[field]))
                parsed.port
            except ValueError:
                valid = False
            if not valid:
                raise ValueError(f"Invalid HTTPS {field} for community plugin {entry['id']}")
        if not urlsplit(entry["url"]).path.lower().endswith(".amod"):
            raise ValueError(f"Community plugin URL must end in .amod: {entry['id']}")
    return catalog


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True)


def last_commit_dates():
    dates = {}
    date = None
    for line in git("log", "--format=@@%cI", "--name-only", "--no-renames", "--", "rules/common", "mitm").splitlines():
        if line.startswith("@@"):
            date = datetime.fromisoformat(line[2:]).astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat()
        elif line and date:
            dates.setdefault(line, date)
    dirty = set(git("diff", "--name-only", "HEAD", "--", "rules/common", "mitm").splitlines())
    dirty.update(git("ls-files", "--others", "--exclude-standard", "--", "rules/common", "mitm").splitlines())
    return dates, dirty


def resource_entry(path, dates, dirty):
    contents = (ROOT / path).read_bytes()
    source = contents.decode("utf-8")
    title = NAME.search(source)
    icon = ICON.search(source)
    entry = {
        "title": title.group(1) if title else path.stem,
        "icon": icon.group(1) if icon else "",
        "updated": NOW if path.as_posix() in dirty else dates.get(path.as_posix(), ""),
    }
    if path.suffix == ".amrs":
        entry["hosts"] = module_hosts(source)
        script_without_icons = re.sub(r"^[ \t]*icon-(?:light|dark)[ \t]*=[ \t]*[A-Za-z0-9+/=]+[ \t]*\r?\n?", "", source, flags=re.MULTILINE | re.IGNORECASE)
        entry["version"] = hashlib.sha256(script_without_icons.encode("utf-8")).hexdigest()
    return entry


def module_hosts(source):
    return list(dict.fromkeys(
        host.strip()
        for value in HOSTNAME.findall(source)
        for host in value.split(",")
        if host.strip()
    ))


def reject_for(path, rejects):
    base = path.stem
    candidates = [base + "Reject.arrs", re.sub(r"(?:BlockAD|PriceUnlock|Unlock)$", "", base, flags=re.IGNORECASE) + "Reject.arrs"]
    return next((rejects[name.casefold()].as_posix() for name in candidates if name.casefold() in rejects), "")


def main():
    community = validate_community_catalog(ROOT / "hub/community.json")
    print(f"Validated hub/community.json: {len(community['plugins'])} plugins")
    dates, dirty = last_commit_dates()
    modules_path = ROOT / "modules/index.json"
    modules = json.loads(modules_path.read_text()).get("modules", {}) if modules_path.exists() else {}
    modules_by_primary = {m["primary"]: m for m in modules.values()}
    common = sorted((ROOT / "rules/common").glob("*.arrs"))
    mitm = sorted((ROOT / "mitm").glob("*.amrs"))
    rejects = {path.name.casefold(): path.relative_to(ROOT) for path in (ROOT / "mitm").glob("*.arrs")}
    output = ROOT / "hub"
    output.mkdir(exist_ok=True)
    for kind, paths in (("common", common), ("mitm", mitm)):
        resources = {}
        for source in paths:
            path = source.relative_to(ROOT)
            entry = resource_entry(path, dates, dirty)
            if kind == "mitm":
                entry["reject"] = reject_for(path, rejects)
                module = modules_by_primary.get(path.as_posix())
                if module:
                    entry.update(module=module["path"], moduleVersion=module["sha256"], description=module["description"])
                    entry["hosts"] = module_hosts((ROOT / module["path"]).read_text(encoding="utf-8"))
            resources[path.as_posix()] = entry
        (output / f"{kind}.json").write_text(
            json.dumps({"resources": resources}, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        print(f"Updated hub/{kind}.json: {len(resources)} resources")


if __name__ == "__main__":
    main()
