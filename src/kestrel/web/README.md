# Frontend previews

Two browser-ready versions of the original vision board:

- `templates/vision-board.html`: the complete six-section board, recreated as
  HTML/CSS with inline SVG icons and charts at the original 1536 × 1024 size.
- `templates/dashboard.html`: the dashboard on its own, with a responsive layout,
  sample navigation dialogs, and an activity details dialog.

Open either HTML file directly in a browser. No installation or build is needed.
Alternatively, from the repository root:

```powershell
python -m http.server 8000 --directory src/kestrel/web
```

Then visit `http://localhost:8000/templates/vision-board.html` or
`http://localhost:8000/templates/dashboard.html`.

Both pages share `static/css/kestrel.css` and `static/js/kestrel.js`. The frontend
uses the proposal's plain HTML, CSS, and JavaScript stack; Flask integration is
still pending. All values are illustrative, with no live capture or API calls.

The full board retains a fixed poster size to preserve its composition. Use
browser zoom to fit it on smaller displays, or print to PDF with background
graphics enabled. The standalone dashboard adapts to narrow screens.

Text, panels, charts, and connecting lines are web elements. The original bird
logo and footer artwork are reused as CSS background regions from
`static/images/vision-board-reference.png`, copied from the planning reference.
Icons and typography are approximations of the raster reference, so the result
is not pixel-identical. No external fonts, scripts, or asset services are needed.
