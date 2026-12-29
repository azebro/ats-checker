"""Copy the public documentation sources into an isolated MkDocs input tree."""

from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / ".docs-build" / "source"
FILES = (
    "CONTRIBUTING.md",
    "SECURITY.md",
    "THIRD_PARTY_NOTICES.md",
    "DEPENDENCY_INVENTORY.cdx.json",
    "LICENSE",
    "backend/README.md",
    "frontend/README.md",
    "infra/README.md",
    "backend/src/ats_checker/taxonomy/ESCO_PROVENANCE.md",
    "backend/src/ats_checker/taxonomy/SOC_2020_PROVENANCE.md",
)


def main() -> None:
    if DEST.exists():
        shutil.rmtree(DEST)
    DEST.mkdir(parents=True)
    files = [ROOT / path for path in FILES]
    files.extend(sorted((ROOT / "docs").glob("*.md")))
    files.extend(sorted((ROOT / "plans").glob("*.md")))
    files.extend(sorted((ROOT / "docs-site").glob("*.md")))
    for source in files:
        relative = source.relative_to(ROOT)
        if relative.parts[0] == "docs-site":
            relative = Path("guide") / relative.name
        destination = DEST / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix == ".md":
            text = source.read_text(encoding="utf-8")
            # The root README is published as the home page.
            if source.parent == ROOT:
                text = re.sub(r"(?<=\()README\.md(?=[#)])", "index.md", text)
            elif source.parent in (
                ROOT / "backend",
                ROOT / "frontend",
                ROOT / "infra",
                ROOT / "docs",
            ):
                text = re.sub(r"(?<=\()\.\./README\.md(?=[#)])", "../index.md", text)
            if relative == Path("backend/README.md"):
                text = text.replace(
                    "(src/ats_checker/core/config.py)",
                    "(https://github.com/azebro/ats-checker/blob/main/"
                    "backend/src/ats_checker/core/config.py)",
                )
            destination.write_text(text, encoding="utf-8")
        else:
            shutil.copyfile(source, destination)
    (DEST / "index.md").write_text(
        (ROOT / "README.md").read_text(encoding="utf-8"), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
