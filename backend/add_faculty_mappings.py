"""
Add faculty-subject mappings to the database
Run this after populate_aids_data.py
"""

import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from models.database import SessionLocal, FacultySubjectMapping, Base, engine

# Create the new table
Base.metadata.create_all(bind=engine)

db = SessionLocal()

try:
    print("Adding faculty-subject mappings...")
    
    # Faculty-Subject mappings
    mappings = [
        # Dr. Rajesh Kumar (HOD) - F001
        {"faculty_id": "F001", "subject_code": "AIML501"},  # Machine Learning
        {"faculty_id": "F001", "subject_code": "AIML601"},  # Deep Learning
        
        # Dr. Priya Sharma - F002
        {"faculty_id": "F002", "subject_code": "AIML502"},  # Artificial Intelligence
        {"faculty_id": "F002", "subject_code": "AIML602"},  # NLP
        
        # Prof. Amit Verma - F003
        {"faculty_id": "F003", "subject_code": "AIML503"},  # Data Analytics
        {"faculty_id": "F003", "subject_code": "AIML603"},  # Big Data Analytics
        
        # Dr. Sneha Patel - F004
        {"faculty_id": "F004", "subject_code": "AIML301"},  # Programming in C
        {"faculty_id": "F004", "subject_code": "AIML401"},  # Python Programming
        
        # Prof. Vikram Singh - F005
        {"faculty_id": "F005", "subject_code": "AIML504"},  # Web Development
        {"faculty_id": "F005", "subject_code": "AIML302"},  # Web Technologies
        
        # Dr. Ananya Reddy - F006
        {"faculty_id": "F006", "subject_code": "AIML604"},  # Computer Vision
        {"faculty_id": "F006", "subject_code": "AIML701"},  # Advanced Deep Learning
    ]
    
    for mapping in mappings:
        fsm = FacultySubjectMapping(**mapping)
        db.add(fsm)
        print(f"   ✓ {mapping['faculty_id']} -> {mapping['subject_code']}")
    
    db.commit()
    print(f"\n✅ Added {len(mappings)} faculty-subject mappings!")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    db.rollback()
finally:
    db.close()
