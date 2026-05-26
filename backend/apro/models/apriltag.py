from sqlalchemy import Column, Float, Integer, String

from models.base import Base


class Apriltag(Base):
    __tablename__ = "apriltag"

    id     = Column(Integer, primary_key=True)
    pos_x  = Column(Float, nullable=False)
    pos_y  = Column(Float, nullable=False)
    # 통로(aisle) 노드는 zone=NULL. entry/slot/exit/standby 만 enum 값으로 채워진다.
    zone   = Column(String(20), nullable=True)
