"""Reserve a single account for a personal installation."""
from alembic import op
import sqlalchemy as sa

revision = "c4a25c9_owner_slot"
down_revision = "b5570e8cec52"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("owner_slot", sa.Column("id", sa.Integer(), primary_key=True), sa.CheckConstraint("id = 1", name="ck_owner_slot_singleton"))
    op.execute("INSERT INTO owner_slot (id) SELECT 1 WHERE EXISTS (SELECT 1 FROM users)")


def downgrade():
    op.drop_table("owner_slot")
