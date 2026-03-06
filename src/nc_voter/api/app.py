"""FastAPI application for NC Voter interactive map."""

from __future__ import annotations

from contextlib import asynccontextmanager

import duckdb
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from nc_voter.config import DB_PATH

_con: duckdb.DuckDBPyConnection | None = None


def get_db() -> duckdb.DuckDBPyConnection:
    """Return the shared read-only DuckDB connection."""
    assert _con is not None, "Database not initialized"
    return _con


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _con
    _con = duckdb.connect(str(DB_PATH), read_only=True)
    _con.execute("INSTALL spatial; LOAD spatial")
    yield
    _con.close()
    _con = None


app = FastAPI(title="NC Voter Map API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}


# Register route modules
from nc_voter.api.geometry import router as geometry_router  # noqa: E402
from nc_voter.api.layers import router as layers_router  # noqa: E402

app.include_router(geometry_router, prefix="/api")
app.include_router(layers_router, prefix="/api")
