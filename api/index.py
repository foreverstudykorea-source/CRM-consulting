from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.api import app as backend_app, database


@asynccontextmanager
async def lifespan(application):
    database.initialize()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.mount("/", backend_app)
