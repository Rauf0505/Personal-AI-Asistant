"""Reserve a single account for a personal installation."""
from alembic import op

revision = "c4a25c9_owner_slot"
down_revision = "b5570e8cec52"
branch_labels = None
depends_on = None


def upgrade():
    # The development server can already have created this table via create_all.
    op.execute("CREATE TABLE IF NOT EXISTS owner_slot (id INTEGER PRIMARY KEY, CONSTRAINT ck_owner_slot_singleton CHECK (id = 1))")
    op.execute("INSERT INTO owner_slot (id) SELECT 1 WHERE EXISTS (SELECT 1 FROM users) AND NOT EXISTS (SELECT 1 FROM owner_slot WHERE id = 1)")


def downgrade():
    op.drop_table("owner_slot")
