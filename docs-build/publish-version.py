"""Add one documentation version to the GitHub Pages snapshot."""
import argparse
import json
from pathlib import Path
import re
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--site", type=Path, required=True)
parser.add_argument("--pages", type=Path, required=True)
parser.add_argument("--repository", required=True, help="GitHub owner/repository")
parser.add_argument("--tag", required=True)
parser.add_argument("--publish-path", required=True, help="Pages path relative to the site root")
parser.add_argument("--promote", choices=("true", "false"), default="true")
args = parser.parse_args()

segment = r"[A-Za-z0-9][A-Za-z0-9._-]*"
if not re.fullmatch(segment + "/" + segment, args.repository):
    parser.error("Expected a GitHub owner/repository")
if not re.fullmatch(segment, args.tag) or args.tag.lower() in {"latest", "versions.json", "index.html"}:
    parser.error("The tag must be a single URL segment and not a reserved name")
if not (args.site / "index.html").is_file():
    parser.error("Missing index.html in the built site")

if not re.fullmatch(segment + r"(?:/" + segment + r")*", args.publish_path):
    parser.error("The publish path must contain URL-safe relative segments")
root = args.pages / args.publish_path
for parent in root.parents:
    if parent == args.pages:
        break
    if (parent / "repository.json").is_file():
        parser.error("The publish path is inside another documentation site")
if any(path.parent != root for path in root.rglob("repository.json")
       if (path.parent / "versions.json").is_file()):
    parser.error("The publish path contains another documentation site")
manifest = root / "versions.json"
owner_file = root / "repository.json"
if owner_file.exists() and json.loads(owner_file.read_text()) != args.repository.lower():
    parser.error(f"{args.publish_path} is already assigned to a different repository")
versions = json.loads(manifest.read_text()) if manifest.exists() else []
versions = [item for item in versions if item["version"] != "latest"]
record = next((item for item in versions if item["version"] == args.tag), None)
if record is None:
    record = {"version": args.tag, "title": args.tag, "aliases": []}
    versions.append(record)
if args.promote == "true" or not any("latest" in item["aliases"] for item in versions):
    for item in versions:
        item["aliases"] = [alias for alias in item["aliases"] if alias != "latest"]
    record["aliases"].append("latest")
latest = next(item["version"] for item in versions if "latest" in item["aliases"])
versions.sort(key=lambda item: item["version"] != latest)

root.mkdir(parents=True, exist_ok=True)
target = root / args.tag
if target.exists():
    shutil.rmtree(target)
shutil.copytree(args.site, target)
latest_target = root / "latest"
if latest_target.exists():
    shutil.rmtree(latest_target)
shutil.copytree(root / latest, latest_target)
latest_entry = {"version": "latest", "title": "latest", "aliases": []}
manifest.write_text(json.dumps([latest_entry, *versions], indent=2) + "\n", encoding="utf-8")
owner_file.write_text(json.dumps(args.repository.lower()) + "\n", encoding="utf-8")


def redirect(page, destination):
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>SDK documentation</title>
<meta http-equiv="refresh" content="0; url={destination}">
<link rel="canonical" href="{destination}">
<p><a href="{destination}">Open SDK documentation</a></p>
</html>
""", encoding="utf-8")


redirect(root / "index.html", "./latest/")
