"""Build documentation from a checked-out repository in a disposable directory."""
import argparse
import json
import os
import posixpath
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
if not args.navigation and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.version):
    versioned = navigation.with_suffix(f".{args.version}.toml")
    if versioned.is_file():
        navigation = versioned
homepage = "README.md"
duplicate_heading_ids = {}
if args.navigation or navigation.is_file():
    navigation_text = navigation.read_text(encoding="utf-8")
    navigation_options = tomllib.loads(navigation_text)
    homepage = navigation_options.get("homepage", homepage)
    duplicate_heading_ids = navigation_options.get("duplicate_heading_ids", {})
    # The navigation fragment keeps the nav array before optional metadata tables.
    nav_text = navigation_text.split("\n[duplicate_heading_ids]", 1)[0]
    parts.append(re.sub(r"(?m)^homepage\s*=.*\n?", "", nav_text))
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
if duplicate_heading_ids:
    config = config.replace("[project.markdown_extensions]\n",
                            "[project.markdown_extensions]\nattr_list = {}\n", 1)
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
for name in ("examples/README.md", "LICENSE.md", "SECURITY.md", "CONTRIBUTING.md"):
    if (source / name).is_file():
        target = docs / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
if (source / "examples/assets").is_dir():
    shutil.copytree(source / "examples/assets", docs / "examples/assets")
shutil.copytree(profile / "assets", docs / "assets")
overrides = Path("overrides")
if overrides.exists():
    shutil.rmtree(overrides)
shutil.copytree(theme / "overrides", overrides)
homepage_source = (source / homepage).resolve()
if source not in homepage_source.parents:
    parser.error("Homepage must be inside the source checkout")
shutil.copyfile(homepage_source, docs / "index.md")
if homepage != "README.md":
    # Preserve the repository README as a separate target for existing links.
    if (source / "README.md").is_file():
        shutil.copyfile(source / "README.md", docs / "repository-readme.md")
    staged_homepage = docs / homepage
    if staged_homepage.is_file():
        staged_homepage.unlink()

for file in docs.rglob("*.md"):
    published_path = file.relative_to(docs).as_posix()
    source_path = {"index.md": homepage, "repository-readme.md": "README.md"}.get(
        published_path, published_path
    )

    def rewrite_link(match):
        path = match[2]
        destination = posixpath.normpath(posixpath.join(posixpath.dirname(source_path), path))
        if destination == homepage:
            destination = "index.md"
        elif destination == "README.md" and homepage != "README.md":
            destination = "repository-readme.md"
        elif destination == "docs" and homepage == "docs/README.md":
            destination = "index.md"
        elif (destination != ".." and not destination.startswith("../")
              and not (docs / destination).exists() and (source / destination).exists()):
            kind = "tree" if (source / destination).is_dir() else "blob"
            return match[1] + f"{repo_url}/{kind}/{args.version}/{destination}"
        elif source_path == published_path:
            return match[0]
        relative = posixpath.relpath(destination, posixpath.dirname(published_path) or ".")
        return match[1] + relative

    text = file.read_text(encoding="utf-8")
    text = re.sub(r"(\]\()((?![a-zA-Z][a-zA-Z0-9+.-]*:|/|#)[^\s)#]+)",
                  rewrite_link, text)
    for heading in duplicate_heading_ids.get(source_path, []):
        pattern = re.compile(r"(?m)^#{1,6} " + re.escape(heading) + r"$")
        matches = list(pattern.finditer(text))
        for occurrence, match in reversed(list(enumerate(matches))[1:]):
            anchor = f"{heading.lower()}-{occurrence}"
            text = text[:match.end()] + f" {{#{anchor}}}" + text[match.end():]
    file.write_text(text, encoding="utf-8")
subprocess.run(["zensical", "build", "--clean"], check=True)
