For the current UI and database demo, use [Pipeline demo](docs/pipeline-demo.md).

Historical walkthrough for class 10/6/2026

Start webapp: -----------------------

.\.venv\Scripts\python.exe -m src.kestrel.web.app


Example Websites: ---------------------

$domains = @("youtube.com", "github.com", "onlinecasino-demo.com", "random-useless-site.com")

foreach ($domain in $domains) {
    $event = @{
        ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
        uid = [guid]::NewGuid().ToString()
        "id.orig_h" = "192.0.2.10"
        query = $domain
    } | ConvertTo-Json

    Invoke-RestMethod `
        -Uri "http://127.0.0.1:5000/api/events" `
        -Method Post `
        -ContentType "application/json" `
        -Body $event
}


Check Classifications: ------------------
.\.venv\Scripts\python.exe -c "import sqlite3; db=sqlite3.connect('instance/kestrel.sqlite3'); rows=db.execute('SELECT e.domain, c.category_id, c.method, c.reason FROM dns_events e JOIN classification_results c ON e.event_id=c.event_id ORDER BY e.timestamp DESC LIMIT 20'); print('DOMAIN | CATEGORY | METHOD | REASON'); [print(' | '.join(row)) for row in rows]; db.close()"
