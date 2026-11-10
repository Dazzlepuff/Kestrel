# Dashboard category filter update

The Settings navigation option and its unused dialog/icon are removed. The
dashboard now has a **Hide Unknown** checkbox beside the time range controls.
Its default is off; the browser remembers the user's last choice. Filtering
still works if local browser storage is blocked.

When enabled, only requests with completed, known categories contribute to the
summary counts, category percentages, top domains, hourly traffic, client IP
counts, and activity indicators. Recent classifications show the latest 20
matching requests across all time, as labeled. Filtering happens before ranking
and row limits so a large number of newer Unknown requests cannot crowd out
older known results. The page reports how many requests were hidden in the
selected time range. Unknown and unclassified requests remain in the database.

The API accepts `exclude_unknown=true` on summary, top-domains, client-activity,
traffic-over-time, alerts, and recent-classifications. Omitting it preserves the
original all-category behavior. Invalid filter values return HTTP 400. Model
weights, prediction thresholds, and historical classifications are unchanged.

## Validation

64 runtime tests and 9 JavaScript dashboard tests passed locally. Regression
fixtures cover 150 newer Unknown requests, older known classifications, pending,
failed, and missing results, time boundaries, all analytics views, preference
persistence, storage failures, and out-of-order refresh responses. A browser
smoke test has been updated for Settings removal and checkbox persistence;
it requires the optional browser-testing dependencies to run.

## Apply to the existing portable kit

Create the small update ZIP with:

```powershell
python scripts/build_dashboard_package.py
```

The package contains source and tests, without model weights, lookup datasets,
CPU dependency wheels, or collected traffic. On the Windows laptop connected
to Omada Wi-Fi, extract the ZIP and run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Update-KestrelDashboard.ps1
```

Enter the Proxmox root password locally. The updater checks the pinned server
key, backs up the database/configuration/source, and layers application code on
the cached CPU image. It runs the runtime suite and real model probe before
activation, retaining credentials and the existing model/database mounts.
Activation failure restores the previous app/configuration without replacing
the traffic database. No venue Internet is needed once the ZIP is downloaded.

Wait for `Dashboard update deployment passed.` Keep the dashboard SSH tunnel
open and reload `http://127.0.0.1:3000`; the checkbox appears next to Time range.
The workstation running Codex has not independently reached the private server.
Machine-side deployment remains pending until the updater passes there.
