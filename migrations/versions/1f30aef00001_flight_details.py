"""Store flight identifiers, motion and distance."""

import sqlalchemy as sa
from alembic import op

revision = "1f30aef00001"
down_revision = "0b21aef00001"
branch_labels = None
depends_on = None

_TEXT_FIELDS = ("flight_iata", "flight_icao")
_NUMBER_FIELDS = ("speed_kmh", "course_deg", "distance_km")


def upgrade() -> None:
    for name in _TEXT_FIELDS:
        op.add_column("aircraft", sa.Column(name, sa.String()))
    for name in _NUMBER_FIELDS:
        op.add_column("aircraft", sa.Column(name, sa.Float()))
    op.execute(
        "UPDATE aircraft SET flight_icao = callsign, callsign = NULL, "
        "alt = ROUND(alt / 0.3048) WHERE source = 'airlabs'"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE aircraft SET callsign = COALESCE(flight_icao, callsign), "
        "alt = ROUND(alt * 0.3048) WHERE source = 'airlabs'"
    )
    for name in (*_TEXT_FIELDS, *_NUMBER_FIELDS):
        op.drop_column("aircraft", name)
