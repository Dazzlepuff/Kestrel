"""Verify the deployed dashboard controls and known-category API filter."""
import base64
import json
import os
import time
from urllib.request import Request, urlopen


def main():
    auth = base64.b64encode((os.environ['KESTREL_DASHBOARD_USER'] + ':' +
                            os.environ['KESTREL_DASHBOARD_PASSWORD']).encode()).decode()

    def get(path, as_json=True):
        request = Request('http://127.0.0.1:8000' + path, headers={'Authorization': 'Basic ' + auth})
        with urlopen(request, timeout=15) as response:
            return json.load(response) if as_json else response.read().decode()

    script = get('/static/js/kestrel.js', False)
    assert 'id="hide-unknown"' in script and '<span>Settings</span>' not in script
    end = int(time.time()) + 1
    params = '?start=' + str(end - 86400) + '&end=' + str(end)
    summary = get('/api/summary' + params + '&exclude_unknown=true')
    assert summary['excluded_dns_requests'] >= 0
    assert all(row['category_id'] != 'unknown' for row in summary['category_counts'])
    recent = get('/api/recent-classifications?exclude_unknown=true')['events']
    assert all(row['category_id'] and row['category_id'] != 'unknown'
               and row['status'] == 'completed' for row in recent)
    all_requests = get('/api/summary' + params)
    assert all_requests['total_dns_requests'] >= summary['total_dns_requests']
    print(json.dumps({'settings_menu': 'removed', 'hide_unknown': 'ok',
                      'known_requests': summary['total_dns_requests'],
                      'hidden_requests': summary['excluded_dns_requests']}))


if __name__ == '__main__':
    main()
