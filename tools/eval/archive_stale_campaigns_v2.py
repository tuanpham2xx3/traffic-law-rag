"""Non-destructive, hash-verified campaign archive."""
import hashlib
import shutil
from pathlib import Path

def archive_campaigns(source_root: Path, archive_root: Path, keep: set[str]) -> dict:
    source_root=source_root.resolve(strict=True); archive_root=archive_root.resolve()
    if archive_root.exists() or archive_root.is_relative_to(source_root):
        raise ValueError('archive_target')
    entries=[]
    for root in sorted(source_root.glob('calibrated-evidence-policy-v*')):
        if root.name in keep: continue
        for p in sorted(root.rglob('*')):
            if p.is_symlink(): raise ValueError('archive_symlink')
            if p.is_file():
                entries.append((p,p.relative_to(source_root),hashlib.sha256(p.read_bytes()).hexdigest()))
    archive_root.mkdir(parents=True)
    for p,rel,pin in entries:
        dst=archive_root/rel; dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(p,dst)
        if hashlib.sha256(dst.read_bytes()).hexdigest()!=pin or hashlib.sha256(p.read_bytes()).hexdigest()!=pin:
            raise ValueError('archive_drift')
    return {'archive_root':str(archive_root),'keep':sorted(keep),'files':[{'path':str(rel),'sha256':pin} for _,rel,pin in entries]}
