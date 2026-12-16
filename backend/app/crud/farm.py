"""Thao tác CSDL cho bảng farms."""

from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload
from app.models.farm import Farm
from app.schemas.farm import FarmCreate, FarmUpdate


def create_farm(db: Session, user_id: int, farm_in: FarmCreate) -> Farm:
    """Tạo mới 1 farm thuộc về user_id."""
    db_farm = Farm(
        owner_id=user_id, name=farm_in.name, location_text=farm_in.location_text
    )
    db.add(db_farm)
    db.commit()
    db.refresh(db_farm)
    return db_farm


def get_farms_by_user(db: Session, user_id: int, *, limit: int = 50, offset: int = 0) -> list[Farm]:
    """Lấy toàn bộ farm thuộc về 1 user (kèm owner để trả owner_name)."""
    return (
        db.query(Farm)
        .options(joinedload(Farm.owner))
        .filter(Farm.owner_id == user_id, Farm.archived_at.is_(None))
        .order_by(Farm.created_at.desc(), Farm.id.desc())
        .offset(offset).limit(limit)
        .all()
    )


def list_farms(db: Session, *, owner_id: int | None = None, limit: int = 50, offset: int = 0) -> list[Farm]:
    """Liệt kê farm chưa archive; lọc theo owner khi có owner_id (admin xem tất cả khi None)."""
    query = (
        db.query(Farm)
        .options(joinedload(Farm.owner))
        .filter(Farm.archived_at.is_(None))
    )
    if owner_id is not None:
        query = query.filter(Farm.owner_id == owner_id)
    return query.order_by(Farm.created_at.desc(), Farm.id.desc()).offset(offset).limit(limit).all()


def count_farms(db: Session, *, owner_id: int | None = None) -> int:
    """Đếm farm chưa archive (cùng bộ lọc với `list_farms`) cho header phân trang."""
    query = db.query(func.count(Farm.id)).filter(Farm.archived_at.is_(None))
    if owner_id is not None:
        query = query.filter(Farm.owner_id == owner_id)
    return int(query.scalar() or 0)


def get_farm_by_id(db: Session, farm_id: int, *, for_update: bool = False) -> Farm | None:
    """Lấy 1 farm theo id (kèm owner khi chỉ đọc)."""
    if for_update:
        # FOR UPDATE không đi cùng outer join của joinedload trên PostgreSQL.
        query = (
            db.query(Farm)
            .filter(Farm.id == farm_id, Farm.archived_at.is_(None))
            .populate_existing().with_for_update()
        )
    else:
        query = (
            db.query(Farm)
            .options(joinedload(Farm.owner))
            .filter(Farm.id == farm_id, Farm.archived_at.is_(None))
        )
    return query.first()


def update_farm(db: Session, db_farm: Farm, farm_in: FarmUpdate) -> Farm:
    """Cập nhật thông tin farm."""
    for field, value in farm_in.model_dump(exclude_unset=True).items():
        setattr(db_farm, field, value)
    db.commit()
    db.refresh(db_farm)
    return db_farm


def delete_farm(db: Session, db_farm: Farm) -> None:
    """Ẩn farm khỏi nghiệp vụ nhưng giữ nguyên dữ liệu scan lịch sử."""
    db_farm.archived_at = datetime.now(timezone.utc)
    db.add(db_farm)
    db.commit()
