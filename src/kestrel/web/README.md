# Dashboard and vision board

The frontend uses plain HTML, CSS, and JavaScript:

- `templates/vision-board.html`: the complete six-section board, recreated as
  HTML/CSS with inline SVG icons and charts at the original 1536 × 1024 size.
- `templates/dashboard.html`: the live responsive dashboard served at `/` and
  `/dashboard`, with API-backed charts, domains, alerts, and recent classifications.

Run the Flask application or the Docker deployment to use the live dashboard.
From the repository root, after installing the runtime requirements:

```powershell
python -m src.kestrel.web.app
```

Then visit `http://127.0.0.1:5000`. The dashboard polls the Flask APIs every
three seconds. Static file serving alone cannot provide those API responses.

Both pages share `static/css/kestrel.css` and `static/js/kestrel.js`. The frontend
uses Flask for stored telemetry and classification results. Only the vision
board is an illustrative preview, which can be opened directly as an HTML file.

The full board retains a fixed poster size to preserve its composition. Use
browser zoom to fit it on smaller displays, or print to PDF with background
graphics enabled. The standalone dashboard adapts to narrow screens.

Text, panels, charts, and connecting lines are web elements. The original bird
logo and footer artwork are reused as CSS background regions from
`static/images/vision-board-reference.png`, copied from the planning reference.
Icons and typography are approximations of the raster reference, so the result
is not pixel-identical. No external fonts, scripts, or asset services are needed.
