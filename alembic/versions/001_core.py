from pathlib import Path

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.get_bind().connection.driver_connection.execute(
        Path(__file__).with_suffix(".sql").read_text()
    )


def downgrade():
    raise RuntimeError("Forward-only audit schema. Restore a reviewed backup.")
