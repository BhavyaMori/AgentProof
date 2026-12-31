"""Aggregated API v1 router."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    benchmarks,
    comparisons,
    datasets,
    experiments,
    health,
    models,
    red_team,
    reports,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(datasets.router, prefix="/datasets", tags=["datasets"])
api_router.include_router(experiments.router, prefix="/experiments", tags=["experiments"])
api_router.include_router(benchmarks.router, prefix="/benchmarks", tags=["benchmarks"])
api_router.include_router(red_team.router, prefix="/red-team", tags=["red-team"])
api_router.include_router(comparisons.router, prefix="/comparisons", tags=["comparisons"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
