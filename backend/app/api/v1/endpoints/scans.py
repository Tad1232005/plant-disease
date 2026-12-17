"""API lịch sử và chi tiết Scan: chủ sở hữu, hoặc manager xem hộ User do mình tạo."""

from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.scan import Scan
from app.models.user import User
from app.schemas.scan import GradcamResponse, ScanDetailResponse, ScanHistoryItem
from app.services import scan_service

router = APIRouter(prefix="/scans", tags=["Scans"])


@router.get("/{scan_id}/image", response_class=FileResponse)
def get_scan_image(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    path = scan_service.get_scan_image(db, current_user, scan_id)
    return FileResponse(
        path,
        media_type="image/png" if path.suffix.lower() == ".png" else "image/jpeg",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/{scan_id}/gradcam", response_class=FileResponse)
def get_gradcam_image(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    path = scan_service.get_scan_gradcam(db, current_user, scan_id)
    return FileResponse(
        path,
        media_type="image/png",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/{scan_id}/gradcam", response_model=GradcamResponse)
def create_gradcam_image(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str | int]:
    gradcam_path = scan_service.create_scan_gradcam(db, current_user, scan_id)
    return {"scan_id": scan_id, "gradcam_path": gradcam_path}


@router.get("/history", response_model=list[ScanHistoryItem])
def get_scan_history(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    farm_id: int | None = Query(default=None, ge=1, description="Lọc kết quả theo Farm ID"),
    user_id: int | None = Query(default=None, ge=1, description="Manager xem hộ User do mình tạo"),
    response: Response = None,  # type: ignore[assignment]
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Scan]:
    """Lịch sử scan của chính tài khoản; Manager xem thêm được của User do mình tạo."""
    items, total = scan_service.list_history(
        db,
        current_user,
        limit=limit,
        offset=offset,
        farm_id=farm_id,
        target_user_id=user_id,
    )
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Limit"] = str(limit)
        response.headers["X-Offset"] = str(offset)
    return items


@router.get("/{scan_id}", response_model=ScanDetailResponse)
def get_scan(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Lấy chi tiết scan nếu là chủ sở hữu hoặc manager của managed user."""
    return scan_service.get_scan_detail(db, current_user, scan_id)


@router.delete("/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scan(
    scan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Xóa scan nếu là chủ sở hữu."""
    scan_service.delete_scan(db, current_user, scan_id)
