# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Central logging setup. Modules log through ``logging.getLogger(__name__)``."""

import logging

from app.core.request_id import install_request_id_log_records

LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] [request_id=%(request_id)s] %(message)s"


def configure_logging(level: str) -> None:
    install_request_id_log_records()
    # basicConfig is a no-op when handlers already exist (e.g. pytest's log capture),
    # so the level is applied separately to always take effect.
    logging.basicConfig(format=LOG_FORMAT)
    logging.getLogger().setLevel(level)


def describe_database_error(error: Exception) -> str:
    """A summary of a database error that is safe to log: its type, SQLSTATE, table and
    constraint.

    Never the message itself: PostgreSQL's DETAIL can quote the failing row ("Failing row
    contains (...)") with the phone number, address or password hash it holds.
    """
    original = getattr(error, "orig", None)
    diagnostics = getattr(original, "diag", None)
    parts = [
        f"error={type(original or error).__name__}",
        f"sqlstate={getattr(original, 'sqlstate', None)}",
        f"table={getattr(diagnostics, 'table_name', None)}",
        f"constraint={getattr(diagnostics, 'constraint_name', None)}",
    ]
    return ", ".join(parts)
