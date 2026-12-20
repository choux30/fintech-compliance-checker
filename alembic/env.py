import os

from sqlalchemy import create_engine

from alembic import context

url = os.getenv("ADMIN_DATABASE_URL") or os.environ["DATABASE_URL"]
with create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1)).connect() as conn:
    context.configure(connection=conn)
    with context.begin_transaction():
        context.run_migrations()
