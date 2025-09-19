from pathlib import Path
import shutil
import mimetypes
from datetime import datetime
from cpa.core.logger import get_logger

log = get_logger("cpa.files")

def _capture_date(p: Path) -> str:
    try:
        ts = p.stat().st_mtime
        d = datetime.fromtimestamp(ts)
        return d.strftime8("%Y-%m")
    except Exception:
        return "unknown"

def _type_dir(p: Path) -> str:
    mtype, _ = mimetypes.guess_type(p.name)
    if not mtype: return "other"
    return mtype.split("/")[0]

def organize(src: str, dest: str, by_date=True, by_type=True, dry_run=False) -> int:
    src_p, dest_p = Path(src), Path(dest)
    assert src_p.exists() and dest_p.exists(), "src/dest must exist"
    moved = 0
    for p in src_p.rglob("*"):
        if not p.is_file(): continue
        parts = []
        if by_type: parts.append(_type_dir(p))
        if by_date: parts.append(_capture_date(p))
        target_dir = dest_p.joinpath(*parts) if parts else dest_p
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / p.name
        if dry_run:
            log.info(f"DRY RUN: {p} -> {target}")
        else:
            # Avoid overwriting: add suffix if exists
            final = target
            i = 1
            while final.exists():
                final = target.with_name(f"{target.stem}_{i}{target.suffix}")
                i += 1
            shutil.move(str(p), str(final))
            log.info(f"Moved: {p} -> {final}")
            moved += 1
    return moved