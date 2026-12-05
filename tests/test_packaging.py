"""The HACS ZIP must contain a complete integration at the archive root."""

from pathlib import Path
import hashlib
import importlib.util
import json
import zipfile

ROOT = Path(__file__).parents[1]


def load_builder():
    spec = importlib.util.spec_from_file_location("release_builder", ROOT / "scripts/build_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_release_archive_and_checksum(tmp_path):
    archive = load_builder().build(tmp_path)
    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist())
        assert {
            "__init__.py",
            "config_flow.py",
            "manifest.json",
            "translations/fr.json",
            "brand/icon.png",
            "frontend/ix3-charge-card.js",
            "frontend/ix3-charging.webp",
        } <= names
        assert not any(n.startswith(("custom_components/", "tests/")) or "__pycache__" in n for n in names)
        manifest = json.loads(z.read("manifest.json"))
        assert manifest["version"] == "0.2.0"
        assert manifest["documentation"].endswith("/ix3-charge-manager#readme")
        assert manifest["codeowners"] == ["@tomtom14z"]
        assert z.testzip() is None
    assert hashlib.sha256(archive.read_bytes()).hexdigest() in (tmp_path / "SHA256SUMS").read_text()


def test_build_is_reproducible(tmp_path):
    builder = load_builder()
    first = builder.build(tmp_path / "first").read_bytes()
    second = builder.build(tmp_path / "second").read_bytes()
    assert first == second
