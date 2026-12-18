"""API endpoint quản lý Farm."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.farm import FarmCreate, FarmUpdate, FarmResponse
from app.services import farm_service
from app.api.deps import require_role
from app.models.user import User

router = APIRouter(prefix="/farms", tags=["Farms"])


@router.post(
    "",
    response_model=FarmResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_farm(
    farm_in: FarmCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("manager")),
):
    """Manager tạo farm mới thuộc quyền sở hữu của chính mình."""
    return farm_service.create_farm(db, current_user, farm_in)


@router.get("", response_model=list[FarmResponse])
def list_farms(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    owner_id: int | None = Query(None, ge=1, description="Admin lọc theo chủ farm"),
    response: Response = None,  # type: ignore[assignment]
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("manager", "admin")),
):
    """Manager lấy farm do chính mình sở hữu; admin lấy tất cả (lọc owner_id nếu có).

    Trả `X-Total-Count/X-Limit/X-Offset` để client phân trang.
    """
    items, total = farm_service.list_farms(
        db, current_user, owner_id=owner_id, limit=limit, offset=offset
    )
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Limit"] = str(limit)
        response.headers["X-Offset"] = str(offset)
    return items


@router.get("/{farm_id}", response_model=FarmResponse)
def get_farm(
    farm_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("manager", "admin")),
):
    """Manager lấy chi tiết farm mình sở hữu; admin xem được mọi farm (read-only)."""
    return farm_service.get_farm(db, current_user, farm_id, allow_admin=True)


@router.put("/{farm_id}", response_model=FarmResponse)
def update_farm(
    farm_id: int,
    farm_in: FarmUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("manager")),
):
    """Manager cập nhật farm do chính mình sở hữu."""
    return farm_service.update_farm(db, current_user, farm_id, farm_in)


@router.delete("/{farm_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_farm(
    farm_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("manager")),
):
    """Manager xóa farm do chính mình sở hữu."""
    farm_service.delete_farm(db, current_user, farm_id)
