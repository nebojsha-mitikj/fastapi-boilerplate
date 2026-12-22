from fastapi import APIRouter

from app.routers.v1 import projects, tasks

router = APIRouter()
router.include_router(projects.router)
router.include_router(tasks.router)
