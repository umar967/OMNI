from alembic import context
from Backend.database import engine, documents

with engine(admin=True).begin() as connection:
    context.configure(connection=connection, target_metadata=documents.metadata)
    context.run_migrations()
