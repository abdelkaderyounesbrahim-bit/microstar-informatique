"""Prevent runtime users from modifying or deleting administrator audit events."""
from alembic import op

revision = "admin_audit_append_only_20261211"
down_revision = "remove_redundant_idx_20261211"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # SQLite is used for isolated unit tests; PostgreSQL is the production database.
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            """
            CREATE FUNCTION protect_admin_audit_log_mutations()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION 'administrator audit records are append-only';
            END;
            $$
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_admin_audit_append_only
            BEFORE UPDATE OR DELETE ON admin_audit_logs
            FOR EACH ROW
            EXECUTE FUNCTION protect_admin_audit_log_mutations()
            """
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_admin_audit_append_only ON admin_audit_logs")
        op.execute("DROP FUNCTION IF EXISTS protect_admin_audit_log_mutations()")
