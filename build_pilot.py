"""Build only allowlisted tracked source files, never a live OMNI workspace."""
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parent
    tracked = set(subprocess.check_output(['git','ls-files'],cwd=root,text=True).splitlines())
    files = {'Dockerfile', '.dockerignore'}
    for rule in (root/'.dockerignore').read_text().splitlines():
        if rule.startswith('!'):
            files.update(p.relative_to(root).as_posix() for p in root.glob(rule[1:])
                         if p.relative_to(root).as_posix() in tracked)
        else:
            files.discard(rule)
    with tempfile.TemporaryDirectory() as staging:
        total = 0
        for name in sorted(files):
            source = root/name
            total += source.stat().st_size
            if total > 5_000_000 or source.resolve() != source:
                raise SystemExit(f'Unexpected build input: {name}')
            dest = Path(staging)/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,dest)
        print(f'Pilot build: {len(files)} files, {total:,} bytes',flush=True)
        subprocess.run(['docker','build','-t','omni-pilot:local',staging],check=True)


if __name__ == '__main__':
    main()
