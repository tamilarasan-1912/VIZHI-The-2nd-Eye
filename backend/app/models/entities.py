from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


def _device_fk() -> Mapped[uuid.UUID]:
    return mapped_column(
        Uuid, ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (CheckConstraint("platform IN ('ios', 'android')", name="platform"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    install_id_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(16), nullable=False)
    app_version: Mapped[str] = mapped_column(String(32), nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = _created_at()
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    preferences: Mapped[UserPreferences] = relationship(
        back_populates="device", cascade="all, delete-orphan", passive_deletes=True
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = _uuid_pk()
    device_id: Mapped[uuid.UUID] = _device_fk()
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    issued_at: Mapped[datetime] = _created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by: Mapped[uuid.UUID | None] = mapped_column(Uuid)


class UserPreferences(Base):
    __tablename__ = "user_preferences"
    __table_args__ = (
        CheckConstraint("locale IN ('en', 'ta')", name="locale"),
        CheckConstraint("speech_rate >= 0.5 AND speech_rate <= 2.0", name="speech_rate"),
        CheckConstraint("alert_frequency IN ('low', 'normal', 'high')", name="alert_frequency"),
        CheckConstraint("p4_min_interval_s >= 3 AND p4_min_interval_s <= 600", name="p4_interval"),
    )

    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("devices.id", ondelete="CASCADE"), primary_key=True
    )
    locale: Mapped[str] = mapped_column(String(2), nullable=False, default="en")
    speech_rate: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    haptics_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    spatial_audio_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    alert_frequency: Mapped[str] = mapped_column(String(8), nullable=False, default="normal")
    p4_min_interval_s: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    screen_curtain_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    auto_torch: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cloud_assist_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    history_sync_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    device: Mapped[Device] = relationship(back_populates="preferences")


class UsageSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("network_mode IN ('online', 'offline')", name="network_mode"),
        CheckConstraint("ended_at IS NULL OR ended_at >= started_at", name="ended_after_start"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    device_id: Mapped[uuid.UUID] = _device_fk()
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    network_mode: Mapped[str] = mapped_column(String(8), nullable=False)
    started_at: Mapped[datetime] = _created_at()
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlertHistory(Base):
    __tablename__ = "alert_history"
    __table_args__ = (
        CheckConstraint("priority >= 0 AND priority <= 4", name="priority"),
        CheckConstraint("source IN ('on_device', 'cloud')", name="source"),
        CheckConstraint("locale IN ('en', 'ta')", name="locale"),
        CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="conf"),
        Index("ix_alert_history_device_created", "device_id", text("created_at DESC")),
        Index("ix_alert_history_device_priority", "device_id", "priority"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("sessions.id", ondelete="SET NULL")
    )
    priority: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    locale: Mapped[str] = mapped_column(String(2), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"
    __table_args__ = (
        Index(
            "uq_emergency_contacts_one_primary",
            "device_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    device_id: Mapped[uuid.UUID] = _device_fk()
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone_e164: Mapped[str] = mapped_column(String(16), nullable=False)
    relationship: Mapped[str | None] = mapped_column(String(50))
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
