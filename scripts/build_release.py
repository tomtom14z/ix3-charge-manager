"""Build the release ZIP consumed by HACS, without cache/test/config files."""

from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "ix3_charge_manager"
EXCLUDED = {"__pycache__", ".DS_Store"}


def build(output_directory=None):
    component = ROOT / "custom_components" / DOMAIN
    manifest = json.loads((component / "manifest.json").read_text())
    hacs = json.loads((ROOT / "hacs.json").read_text())
    if hacs.get("zip_release") is not True or hacs.get("filename") != f"{DOMAIN}.zip":
        raise ValueError("hacs.json must name the release archive")
    for key in ("domain", "name", "version", "documentation", "issue_tracker", "codeowners"):
        if not manifest.get(key):
            raise ValueError(f"Missing manifest field: {key}")
    target_dir = Path(output_directory) if output_directory else ROOT / "dist"
    target_dir.mkdir(parents=True, exist_ok=True)
    archive = target_dir / hacs["filename"]
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(component.rglob("*")):
            if not path.is_file() or any(p in EXCLUDED for p in path.parts) or path.suffix == ".pyc":
                continue
            info = zipfile.ZipInfo(path.relative_to(component).as_posix(), date_time=(2026, 12, 5, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, path.read_bytes())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (target_dir / "SHA256SUMS").write_text(f"{digest}  {archive.name}\n")
    return archive


if __name__ == "__main__":
    print(build())
