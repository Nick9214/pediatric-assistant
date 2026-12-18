"""Router that groups all the version 1 endpoints of the assistant service."""

from fastapi import APIRouter

from app.api.assistant_v1.endpoints import answers_api

api_router = APIRouter()
api_router.include_router(answers_api.router, tags=["answers"])
