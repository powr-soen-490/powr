# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database queries for sign-up and login. The service commits or rolls back."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class LoginRow:
    """The account a login email belongs to, with its first restaurant membership."""

    user_id: UUID
    email: str
    password_hash: str
    restaurant_id: UUID
    role: str


def find_user_id(db: Session, email: str) -> UUID | None:
    row = db.execute(
        text("SELECT id FROM users WHERE LOWER(email) = :email"), {"email": email}
    ).first()
    return row.id if row is not None else None


def insert_restaurant(db: Session, name: str) -> tuple[UUID, str]:
    row = db.execute(
        text("INSERT INTO restaurants (name) VALUES (:name) RETURNING id, name"),
        {"name": name},
    ).one()
    return row.id, row.name


def insert_user(db: Session, email: str, password_hash: str) -> tuple[UUID, str]:
    row = db.execute(
        text("""
            INSERT INTO users (email, password_hash)
            VALUES (:email, :password_hash)
            RETURNING id, email
        """),
        {"email": email, "password_hash": password_hash},
    ).one()
    return row.id, row.email


def insert_membership(db: Session, restaurant_id: UUID, user_id: UUID, role: str) -> None:
    db.execute(
        text("""
            INSERT INTO restaurant_memberships (restaurant_id, user_id, role)
            VALUES (:restaurant_id, :user_id, :role)
        """),
        {"restaurant_id": restaurant_id, "user_id": user_id, "role": role},
    )


def insert_eula_acceptance(db: Session, user_id: UUID, eula_version: str) -> None:
    db.execute(
        text("""
            INSERT INTO eula_acceptances (user_id, eula_version)
            VALUES (:user_id, :eula_version)
        """),
        {"user_id": user_id, "eula_version": eula_version},
    )


def find_login(db: Session, email: str) -> LoginRow | None:
    row = db.execute(
        text("""
            SELECT u.id AS user_id, u.email, u.password_hash, rm.restaurant_id, rm.role
            FROM users u
            JOIN restaurant_memberships rm ON rm.user_id = u.id
            WHERE LOWER(u.email) = :email
            ORDER BY rm.created_at ASC
            LIMIT 1
        """),
        {"email": email},
    ).first()
    if row is None:
        return None
    return LoginRow(
        user_id=row.user_id,
        email=row.email,
        password_hash=row.password_hash,
        restaurant_id=row.restaurant_id,
        role=row.role,
    )
