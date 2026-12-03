from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.db import init_db
from app.routers import meta, scans, users


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=f"{config.APP_NAME} API",
    description="Photo of an ingredient label -> personalized allergen check. "
                "A quick second check, never a replacement for the package label.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meta.router)
app.include_router(users.router)
app.include_router(scans.router)

# Serve the teammate's uploaded prebuilt React assets on the backend port, too.
# The source remains editable in frontend/src and can be rebuilt with npm.
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
_DIST = Path(__file__).resolve().parents[2] / 'frontend' / 'dist'
if (_DIST / 'index.html').exists():
    app.mount('/assets', StaticFiles(directory=_DIST / 'assets'), name='frontend-assets')
    @app.get('/', include_in_schema=False)
    def frontend_home():
        return FileResponse(_DIST / 'index.html')
    @app.get('/icon.svg', include_in_schema=False)
    def frontend_icon():
        return FileResponse(_DIST / 'icon.svg')
    @app.get('/manifest.webmanifest', include_in_schema=False)
    def frontend_manifest():
        return FileResponse(_DIST / 'manifest.webmanifest')

# ScanIT PWA service worker
@app.get('/sw.js', include_in_schema=False)
def pwa_service_worker():
    return FileResponse(
        _DIST / 'sw.js',
        media_type='application/javascript',
        headers={'Cache-Control':'no-cache'}
    )



from app.account_auth import router as account_router, AccountGate
app.include_router(account_router)
app.add_middleware(AccountGate)
