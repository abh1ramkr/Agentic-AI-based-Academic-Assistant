from models.database import engine, Base
# Import the models to ensure they are registered with Base metadata
from models.database import Assignment, Announcement

print("Creating new tables missing from the database...")
Base.metadata.create_all(bind=engine)
print("Done!")
