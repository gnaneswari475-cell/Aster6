import sqlite3

conn = sqlite3.connect("potholes.db")

conn.execute("DELETE FROM potholes")
conn.execute("DELETE FROM sqlite_sequence WHERE name = 'potholes'")

conn.commit()
conn.close()

print("Database cleared successfully")