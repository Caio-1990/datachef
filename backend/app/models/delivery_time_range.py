from sqlalchemy import Float, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeliveryTimeRangeORM(Base):
    __tablename__ = "delivery_time_ranges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    min_distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    max_distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_class: Mapped[int] = mapped_column(Integer, nullable=False)
    time_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
