from sqlalchemy import Column, String, Float, Integer, BigInteger, DateTime, Text, ForeignKey
from sqlalchemy.sql import func
from database import Base


class Session(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True)
    created_at = Column(DateTime, server_default=func.now())
    label = Column(Text, nullable=True)
    status = Column(String, default="active")
    device_id = Column(String, nullable=True)


class Reading(Base):
    __tablename__ = "readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, ForeignKey("sessions.id"))
    timestamp = Column(BigInteger)
    received_at = Column(DateTime, server_default=func.now())
    conductivity = Column(Float)
    temperature = Column(Float)
    humidity = Column(Float)


class Log(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, server_default=func.now())
    level = Column(String)
    source = Column(String)
    message = Column(Text)
