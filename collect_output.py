"""Copy bounded regular files only; never follow agent-created symlinks."""
import os, pathlib, stat, shutil
base = pathlib.Path(os.environ['RUNNER_TEMP'])
out = base/'nat-artifact'
out.mkdir(exist_ok=True)
remaining = 32*1024*1024
for folder in ('nat-workspace','nat-logs'):
    root = base/folder
    if not root.is_dir() or root.is_symlink(): continue
    for current, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if not d.startswith('.') and not (pathlib.Path(current)/d).is_symlink()]
        for f in files:
            p = pathlib.Path(current)/f
            s = p.lstat()
            if f.startswith('.') or not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size > min(8*1024*1024,remaining): continue
            dest = out/folder/p.relative_to(root)
            dest.parent.mkdir(parents=True,exist_ok=True)
            with p.open('rb') as src, dest.open('wb') as dst: shutil.copyfileobj(src,dst)
            remaining -= s.st_size
