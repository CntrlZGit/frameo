"""FRAMEO production entry point for Enzonic."""
import os
import sys
from pathlib import Path
from hashlib import sha256

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
DATA = ROOT / "data" / "processed"

# Resolve data paths independently of the server's working directory.
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("FRAMEO_ENVIRONMENT", "production")
os.environ.setdefault("FRAMEO_DEBUG", "false")
os.environ.setdefault("FRAMEO_DOCS_ENABLED", "false")
os.environ.setdefault("FRAMEO_TMDB_ENABLED", "false")
os.environ.setdefault("FRAMEO_GEMINI_ENABLED", "false")

for variable, filename in (
    ("FRAMEO_DATABASE_PATH", "frameo.db"),
    ("FRAMEO_USERS_DATABASE_PATH", "frameo_users.db"),
    ("FRAMEO_TMDB_CACHE_PATH", "tmdb_cache.db"),
    ("FRAMEO_GEMINI_CACHE_PATH", "gemini_cache.db"),
):
    os.environ.setdefault(variable, str(DATA / filename))

from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from frameo.api.app import app

# Enable the browser policy only for this deployment entry point.
app.state.browser_integration_access = True

# Replace only the API metadata root in this deployment entry point.
# All original API routes, middleware and lifespan remain intact.
app.router.routes[:] = [
    route for route in app.router.routes
    if not (getattr(route, "path", None) == "/"
            and "GET" in (getattr(route, "methods", None) or ()))
]

# Version the entire module graph, not just app.js: relative imports
# inherit this prefix and cannot reuse a previous release's module cache.
def frontend_revision():
    digest = sha256()
    for source in sorted((FRONTEND / "js").rglob("*.js")):
        digest.update(source.relative_to(FRONTEND).as_posix().encode())
        digest.update(b"\x00")
        digest.update(source.read_bytes())
        digest.update(b"\x00")
    return digest.hexdigest()[:16]


REVISION = frontend_revision()
app.mount(f"/release/{REVISION}/js", StaticFiles(directory=FRONTEND / "js"),
          name="versioned-frontend-js")


@app.get("/", include_in_schema=False)
def frontend_index():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    html = html.replace('src="./js/app.js"', f'src="/release/{REVISION}/js/app.js"')
    return HTMLResponse(html, headers={"Cache-Control": "no-store",
                                       "X-Frameo-Frontend-Revision": REVISION})

# Never mount the repository root or data directory.
for directory in ("assets", "css", "js"):
    app.mount(
        f"/{directory}",
        StaticFiles(directory=FRONTEND / directory),
        name=f"frontend-{directory}",
    )

if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("SERVER_PORT") or os.environ.get("PORT")
               or os.environ.get("FRAMEO_PORT") or "8000")
    uvicorn.run(app, host="0.0.0.0", port=port, workers=1,
                proxy_headers=False)
