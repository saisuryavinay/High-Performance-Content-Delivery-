from fastapi import FastAPI

from app.app_factory import create_app_context
from app.config import get_settings
from app.routes.assets import router as assets_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)
    app.state.ctx = create_app_context(settings)

    @app.get('/healthz')
    def healthz():
        return {'status': 'ok'}

    app.include_router(assets_router, prefix=settings.api_prefix)
    return app


app = create_app()
