"""Read only the isolated body-window counter; never print SDK error bodies."""
import json


def main():
    try:
        from tools.deploy.daytona_fs import _client
        box = _client().get('75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7')
        raw = json.loads(box.fs.download_file(
            '/home/daytona/traffic-rag/incoming/body-window-channel-benchmark-v1/progress.json'))
        if (set(raw) != {'completed', 'total', 'phase'} or raw['total'] != 90
                or type(raw['completed']) is not int or not 0 <= raw['completed'] <= 90
                or raw['phase'] != 'ranking'):
            raise ValueError('invalid_counter')
        print(json.dumps(raw))
    except Exception:
        print(json.dumps({'progress_available': False}))


if __name__ == '__main__':
    main()
