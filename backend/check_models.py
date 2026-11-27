
from app.db.base import Base
from app.models import User

print("\nREGISTERED TABLES")

print(Base.metadata.tables.keys())

print("\nUSER TABLE COLUMNS")

for column in User.__table__.columns:
    print(
        column.name,
        column.type,
        "Nullable:", column.nullable
    )

print("\nUSER TABLE CONSTRAINTS")

for constraint in User.__table__.constraints:
    print(constraint)
