"""Create the initial QuickBite schema.

Revision ID: 0001
Revises:
Create Date: 2026-07-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

rider_status = postgresql.ENUM(
    "available",
    "busy",
    "offline",
    name="rider_status",
    create_type=False,
)
order_status = postgresql.ENUM(
    "created",
    "assigned",
    "picked_up",
    "delivered",
    name="order_status",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    rider_status.create(bind, checkfirst=True)
    order_status.create(bind, checkfirst=True)

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "restaurants",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("restaurant_latitude", sa.Float(), nullable=False),
        sa.Column("restaurant_longitude", sa.Float(), nullable=False),
        sa.CheckConstraint(
            "restaurant_latitude BETWEEN -90 AND 90",
            name="restaurant_latitude_range",
        ),
        sa.CheckConstraint(
            "restaurant_longitude BETWEEN -180 AND 180",
            name="restaurant_longitude_range",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "riders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("rider_latitude", sa.Float(), nullable=False),
        sa.Column("rider_longitude", sa.Float(), nullable=False),
        sa.Column(
            "status",
            rider_status,
            server_default="available",
            nullable=False,
        ),
        sa.CheckConstraint(
            "rider_latitude BETWEEN -90 AND 90",
            name="rider_latitude_range",
        ),
        sa.CheckConstraint(
            "rider_longitude BETWEEN -180 AND 180",
            name="rider_longitude_range",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("restaurant_id", sa.Integer(), nullable=False),
        sa.Column("rider_id", sa.Integer(), nullable=True),
        sa.Column("delivery_latitude", sa.Float(), nullable=False),
        sa.Column("delivery_longitude", sa.Float(), nullable=False),
        sa.Column(
            "status",
            order_status,
            server_default="created",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "delivery_latitude BETWEEN -90 AND 90",
            name="delivery_latitude_range",
        ),
        sa.CheckConstraint(
            "delivery_longitude BETWEEN -180 AND 180",
            name="delivery_longitude_range",
        ),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"]),
        sa.ForeignKeyConstraint(["rider_id"], ["riders.id"]),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("orders")
    op.drop_table("riders")
    op.drop_table("restaurants")
    op.drop_table("customers")

    bind = op.get_bind()
    order_status.drop(bind, checkfirst=True)
    rider_status.drop(bind, checkfirst=True)
