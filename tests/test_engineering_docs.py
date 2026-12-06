"""Keep the engineering handoff entry points and internal links usable."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_engineering_handoff_documents():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for filename in (
        "architecture.md",
        "DECISIONS.md",
        "OPERATIONS.md",
        "ENGINEERING_EVIDENCE.md",
    ):
        path = ROOT / "docs" / filename
        assert f"docs/{filename}" in readme
        content = path.read_text(encoding="utf-8")
        assert content.startswith("# ")
        for link in re.findall(r"\]\(([^)]+)\)", content):
            if "://" not in link and not link.startswith("#"):
                assert (path.parent / link.split("#", 1)[0]).is_file(), link


def test_research_scope_is_explicit():
    architecture = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
    evidence = (ROOT / "docs/ENGINEERING_EVIDENCE.md").read_text(encoding="utf-8")
    assert "not\nan autonomous driving system" in architecture
    assert "not distributed exactly once" in architecture
    assert "GPU execution not verified" in evidence
    assert "No cloud resources were created" in evidence
