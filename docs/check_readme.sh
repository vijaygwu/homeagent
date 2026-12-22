#!/bin/sh
# Checks README.md and docs/architecture.md against the tree. Reads only; changes nothing; needs python3.
#   sh docs/check_readme.sh
# It holds that: every relative link and image names a file that exists; every
# link to a heading of either page names a heading it has; every diagram source
# has its light and its dark file, built from the source as it stands; and the
# counts the two pages state are the counts of the tree.
set -eu
cd "$(dirname "$0")/.."
python3 docs/images/build.py --check
exec python3 - <<'PY'
import os, pathlib, re, sys

pages = {
    name: pathlib.Path(name).read_text()
    for name in ("README.md", "docs/architecture.md")
}
readme = "\n".join(pages.values())
bad = []

# Headings as GitHub names them.
def slug(text):
    text = re.sub(r"[`*]", "", text.strip().lower())
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")

slugs = {
    name: {slug(m) for m in re.findall(r"^#{1,6} (.+)$", text, re.M)}
    for name, text in pages.items()
}
links = 0
for name, text in pages.items():
    here = pathlib.Path(name).parent
    targets = re.findall(r"\]\(([^)\s]+)\)", text)
    targets += re.findall(r'(?:src|srcset|href)="([^"]+)"', text)
    links += len(targets)
    for target in targets:
        if re.match(r"[a-z]+://|mailto:", target):
            continue
        path, _, anchor = target.partition("#")
        page = os.path.normpath(here / path) if path else name
        if not pathlib.Path(page).exists():
            bad.append(f"{name}: no file for {target}")
        elif anchor and page in slugs and anchor not in slugs[page]:
            bad.append(f"{name}: no heading for {target}")

# Each source has both built files, and the README shows each diagram.
for source in sorted(pathlib.Path("docs/images/src").glob("*.svg")):
    for theme in ("light", "dark"):
        built = f"docs/images/{source.stem}.{theme}.svg"
        if not pathlib.Path(built).exists():
            bad.append(f"not built: {built}")
        if built.removeprefix("docs/") not in readme:
            bad.append(f"in neither page: {built}")

# Counts the README states.
def stated(pattern, what):
    found = re.search(pattern, readme)
    if not found:
        bad.append(f"the README no longer states {what}")
        return None
    return int(found.group(1).replace(",", ""))

def hold(pattern, what, real):
    said = stated(pattern, what)
    if said is not None and said != real:
        bad.append(f"{what}: the README says {said}, the tree has {real}")

logs = [f for f in pathlib.Path("docs/decision-logs").glob("[0-9]*.md")]
hold(r"(\d+) numbered entries", "decision-log entries", len(logs))
specs = list(pathlib.Path("docs/specs").glob("*.md"))
hold(r"(\d+) specs", "specs", len(specs))
tests = [f for f in pathlib.Path("server").rglob("test_*.py") if "/tests/" in str(f)]
hold(r"(\d+) `test_\*\.py` files", "server test files", len(tests))
functions = sum(len(re.findall(r"^\s*(?:async )?def test_", f.read_text(), re.M)) for f in tests)
hold(r"([\d,]+) `def test_` functions", "server test functions", functions)
web = [f for f in pathlib.Path("web/src").rglob("*.test.ts*")]
hold(r"(\d+) `\*\.test\.ts\(x\)` files", "screens test files", len(web))
specfiles = [f for f in pathlib.Path("web").rglob("*.spec.ts") if "node_modules" not in f.parts]
hold(r"(\d+) `\*\.spec\.ts` files", "browser test files", len(specfiles))
checks = list(pathlib.Path("scripts").glob("check_*.sh"))
hold(r"\| (\d+) scripts; `make check`", "check scripts", len(checks))

for line in bad:
    print("check_readme:", line)
if bad:
    sys.exit(1)
print(f"check_readme: {links} links and {sum(map(len, slugs.values()))} headings hold, and the counts are the tree's")
PY
