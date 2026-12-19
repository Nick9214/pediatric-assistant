"""Entry point of the demo: the assistant service plus the demo endpoints and page.

Run it from the repository root (the OpenAI key is read from `.env`):
    uv run --env-file .env uvicorn demo.main_demo:app --port 8000
then open http://localhost:8000/demo/

The service itself (`app/main_assistant.py`) knows nothing of the demo: this module
builds a second app with the same startup and the same public routes, and adds
- `/v1/demo/*`: a traced answer, the scenarios and the evaluation view;
- `/demo/`: the static page in `frontend/`.
So the public `POST /v1/answers` behaves the same in both apps.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.assistant_v1.api import api_router
from app.main_assistant import lifespan
from demo.api.demo_api import router as demo_router

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

app = FastAPI(title="PALM pediatric assistant — demo", version="0.1.0", lifespan=lifespan)
app.include_router(api_router, prefix="/v1")
app.include_router(demo_router, prefix="/v1/demo")
app.mount("/demo", StaticFiles(directory=FRONTEND_DIR, html=True), name="demo")


@app.get("/", include_in_schema=False)
def redirect_to_demo() -> RedirectResponse:
    """Send the browser to the demo page."""
    return RedirectResponse("/demo/")


@app.get("/health")
def read_health() -> dict[str, str]:
    """Report that the service is up.

    Returns:
        A fixed status payload.
    """
    return {"status": "ok"}
