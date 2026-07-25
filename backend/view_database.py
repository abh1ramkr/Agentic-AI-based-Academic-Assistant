import sqlite3
import sys

# Set UTF-8 encoding for output
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Connect to database
conn = sqlite3.connect('academic_assistant.db')
cursor = conn.cursor()

# Get all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()

print("=" * 60)
print("DATABASE OVERVIEW")
print("=" * 60)
print(f"\nTotal Tables: {len(tables)}\n")

for table in tables:
    table_name = table[0]
    print(f"\n{'='*60}")
    print(f"TABLE: {table_name}")
    print('='*60)
    
    # Get row count
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    count = cursor.fetchone()[0]
    print(f"Total Rows: {count}")
    
    # Get column info
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = cursor.fetchall()
    print(f"\nColumns:")
    for col in columns:
        print(f"  - {col[1]} ({col[2]})")
    
    # Show sample data (first 3 rows)
    if count > 0:
        cursor.execute(f"SELECT * FROM {table_name} LIMIT 3")
        rows = cursor.fetchall()
        col_names = [col[1] for col in columns]
        
        print(f"\nSample Data (first {min(3, count)} rows):")
        for row in rows:
            print(f"\n  Row:")
            for i, col_name in enumerate(col_names):
                val = row[i]
                # Truncate long values
                if val is not None:
                    val_str = str(val)
                    if len(val_str) > 50:
                        val_str = val_str[:50] + "..."
                else:
                    val_str = "NULL"
                print(f"    {col_name}: {val_str}")
    else:
        print("\n(No data in this table)")

conn.close()
print("\n" + "="*60)
print("DATABASE INSPECTION COMPLETE")
print("="*60)
