from fastapi import APIRouter, Depends

from ..auth.deps import get_current_user
from ..db import database as db

router = APIRouter(prefix="/api", tags=["stats"], dependencies=[Depends(get_current_user)])


@router.get("/stats")
def stats() -> dict:
    return db.get_stats()
