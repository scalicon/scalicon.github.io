"""Build documentation from a checked-out repository in a disposable directory."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib
from urllib.error import URLError
from urllib.request import Request, urlopen

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", required=True, type=Path)
parser.add_argument("--organization", required=True)
parser.add_argument("--repository", required=True, help="GitHub owner/repository")
parser.add_argument("--title", required=True)
parser.add_argument("--version", required=True)
parser.add_argument("--navigation", type=Path)
parser.add_argument("--versions", type=Path)
parser.add_argument("--site-url")
parser.add_argument("--offline", action="store_true")
args = parser.parse_args()

if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", args.organization):
    parser.error("Invalid organization profile")
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", args.repository):
    parser.error("Expected a GitHub owner/repository")
root = Path(__file__).resolve().parent
theme = root / "theme"
profile = root / "organizations" / args.organization
profile_text = (profile / "profile.toml").read_text(encoding="utf-8")
brand_keys, brand_tables = profile_text.split("\n[project.theme]\n", 1)
brand_theme, brand_tables = brand_tables.split("\n[", 1)
brand_tables = "[" + brand_tables
base = (theme / "base.toml").read_text(encoding="utf-8")
theme_header, other_tables = base.split("\n[project.theme.icon]", 1)
quote = lambda value: json.dumps(value, ensure_ascii=False)
repo_url = "https://github.com/" + args.repository
counts = {}
if not args.offline:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "docs-build"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    request = Request("https://api.github.com/repos/" + args.repository, headers=headers)
    try:
        with urlopen(request, timeout=15) as response:
            metadata = json.load(response)
        for field, key in (("stargazers_count", "stars"), ("forks_count", "forks")):
            value = metadata.get(field)
            if type(value) is int and value >= 0:
                counts[key] = value
    except (URLError, TimeoutError, ValueError):
        print("Warning: GitHub repository counters unavailable; omitting them", flush=True)

parts = [
    "[project]",
    f"site_name = {quote(args.title)}",
    'docs_dir = "docs"',
    'site_dir = "site"',
    f"repo_url = {quote(repo_url)}",
    'repo_name = "GitHub"',
    brand_keys,
]
if args.site_url:
    parts.append(f"site_url = {quote(args.site_url)}")
navigation = args.navigation or root / "navigation" / (args.repository.lower() + ".toml")
if args.navigation or navigation.is_file():
    parts.append(navigation.read_text(encoding="utf-8"))
parts.extend([
    theme_header, brand_theme.strip(), "[project.theme.icon]" + other_tables, brand_tables,
    "[project.extra.repository_summary]",
    f"version = {quote(args.version)}",
    'version_label = "Documentation version"',
    *(f"{key} = {value}" for key, value in counts.items()),
    "[[project.extra.social]]",
    'icon = "fontawesome/brands/github"',
    f"link = {quote(repo_url)}",
    f"name = {quote(args.title + ' on GitHub')}",
])
if args.versions:
    parts.append(args.versions.read_text(encoding="utf-8"))
config = "\n".join(parts) + "\n"
tomllib.loads(config)
Path("zensical.toml").write_text(config, encoding="utf-8")

source = args.source.resolve()
docs = Path("docs")
if source == Path.cwd() or Path.cwd() / docs in source.parents:
    parser.error("Run from a disposable directory outside the source checkout")
if docs.exists():
    shutil.rmtree(docs)
docs.mkdir()
if (source / "docs").is_dir():
    shutil.copytree(source / "docs", docs / "docs")
for name in ("examples/README.md", "LICENSE.md"):
    if (source / name).is_file():
        target = docs / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
shutil.copytree(profile / "assets", docs / "assets")
overrides = Path("overrides")
if overrides.exists():
    shutil.rmtree(overrides)
shutil.copytree(theme / "overrides", overrides)
shutil.copyfile(source / "README.md", docs / "index.md")
for file in docs.rglob("*.md"):
    root_link = "../" * len(file.parent.relative_to(docs).parts) + "index.md"
    text = file.read_text(encoding="utf-8")
    text = re.sub(r"(\]\()(?:(?:\.\./)+)?README\.md(?=[)#])",
                  lambda match: match[1] + root_link, text)
    file.write_text(text, encoding="utf-8")
subprocess.run(["zensical", "build", "--clean"], check=True)
