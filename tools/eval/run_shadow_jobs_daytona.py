"""Transfer public-data shadow jobs and execute existing isolated Antigravity worker."""
import argparse
import json
from pathlib import Path
from tools.deploy.daytona_fs import _client


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sandbox', required=True)
    parser.add_argument('--jobs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--run-name', required=True)
    parser.add_argument('--timeout', type=int, default=600)
    args = parser.parse_args()
    import re
    if not re.fullmatch(r'[a-z0-9-]{1,80}', args.run_name):
        raise ValueError('Invalid shadow run name')
    sandbox = _client().get(args.sandbox)
    root = '/home/daytona/traffic-rag/incoming/' + args.run_name
    sandbox.fs.upload_file(str(args.jobs.resolve(strict=True)), root + '-jobs.json')
    # Paths are fixed or validated identifiers. Never print env or raw provider exceptions.
    command = ("bash -c 'set -e; set -a; source /home/daytona/traffic-rag/secrets/runtime-antigravity.env; "
        "set +a; export PYTHONDONTWRITEBYTECODE=1; export PYTHONPATH=/home/daytona/traffic-rag/app/current; "
        "exec /home/daytona/traffic-rag/venv/bin/python -B /home/daytona/traffic-rag/incoming/semantic_shadow_worker.py "
        f"--jobs {root}-jobs.json --output {root}-results.json'")
    result = sandbox.process.exec(command, timeout=args.timeout)
    # Do not forward unexpected remote stdout/stderr (including bootstrap/SDK text).
    for line in str(result.result or '').splitlines():
        try:
            metadata = json.loads(line)
        except ValueError:
            continue
        if isinstance(metadata, dict) and set(metadata) == {'completed', 'total', 'ok'}:
            if type(metadata['completed']) is int and type(metadata['total']) is int and type(metadata['ok']) is bool:
                print(json.dumps(metadata))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(sandbox.fs.download_file(root + '-results.json'))
    print('Shadow results downloaded; live service unchanged.')
    return int(getattr(result, 'exit_code', 0) or 0)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        print(json.dumps({'ok': False, 'error_class': 'shadow_transport_failed'}))
        raise SystemExit(1)
