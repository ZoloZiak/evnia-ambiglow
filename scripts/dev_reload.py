"""Opt-in development watcher for the Live Studio daemon."""
import argparse
from pathlib import Path
import subprocess
import time


def snapshot(root):
    paths = [*root.glob('*.py'), *(root / 'evnia_ambiglow').rglob('*.py')]
    result = {}
    for path in paths:
        try:
            info = path.stat()
        except FileNotFoundError:  # atomic editor save in progress
            continue
        result[path] = (info.st_mtime_ns, info.st_size)
    return result


def watch(root, ticks, restart, debounce=1.5):
    previous = snapshot(root)
    changed_at = None
    for now in ticks:
        current = snapshot(root)
        if current != previous:
            previous = current
            changed_at = now
        elif changed_at is not None and now - changed_at >= debounce:
            restart()
            changed_at = None


def reload_source(root, restart):
    try:
        for path in snapshot(root):
            compile(path.read_bytes(), str(path), 'exec')
    except (OSError, SyntaxError) as exc:
        print(f'Skipped restart; source check failed: {exc}', flush=True)
        return False
    restart()
    return True


def ticks():
    while True:
        time.sleep(0.3)
        yield time.monotonic()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='print reload events without touching the daemon')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    print('Watching Python source for Live Studio (Ctrl+C to stop).', flush=True)

    def restart():
        if args.dry_run:
            print('Would restart Live Studio.', flush=True)
            return
        print('Restarting Live Studio...', flush=True)
        subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                        '-File', str(root / 'scripts' / 'restart_ambilight.ps1')],
                       cwd=root, check=True, timeout=35)

    try:
        watch(root, ticks(), lambda: reload_source(root, restart))
    except KeyboardInterrupt:
        return 0
    except (OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'Reload stopped: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
