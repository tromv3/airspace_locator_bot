"""Preserve aircraft identities and index user queries."""

import sqlalchemy as sa
from alembic import op

revision = "0b21aef00001"
down_revision = "9db40a5fe2fa"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table(
        "aircraft", recreate="always", table_kwargs={"sqlite_autoincrement": True}
    ) as batch:
        batch.add_column(sa.Column("callsign", sa.String(), nullable=True))
        batch.create_index("ix_aircraft_user_id", ["user_id"])
    op.execute(
        "UPDATE aircraft SET callsign = reg_number, reg_number = NULL WHERE source = 'opensky'"
    )
    op.create_index("ix_history_user_id", "history", ["user_id"])


def downgrade():
    op.drop_index("ix_history_user_id", table_name="history")
    op.execute("UPDATE aircraft SET reg_number = callsign WHERE source = 'opensky'")
    with op.batch_alter_table("aircraft") as batch:
        batch.drop_index("ix_aircraft_user_id")
        batch.drop_column("callsign")
