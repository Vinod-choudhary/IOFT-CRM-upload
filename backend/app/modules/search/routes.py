from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.modules.search.schemas import GlobalSearchResponse
from app.modules.search.service import global_search
from app.modules.users.user import User


router = APIRouter(prefix="/search", tags=["Global Search"])


@router.get("/", response_model=GlobalSearchResponse)
def search(
    q: str = Query(..., min_length=2, max_length=100),
    limit: int = Query(5, ge=1, le=10),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return global_search(
        db=db,
        query_text=q,
        limit=limit,
        current_user=current_user,
    )
