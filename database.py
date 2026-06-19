import sqlite3

def init_db():
    conn = sqlite3.connect("data.db")
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        Plate TEXT,
        Status TEXT,
        Fine INTEGER,
        Time TEXT,
        Evidence TEXT,
        Video TEXT
    )
    """)

    conn.commit()
    conn.close()


def save_record(plate, status, fine, time, evidence, video):
    conn = sqlite3.connect("data.db")
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO records (Plate, Status, Fine, Time, Evidence, Video)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (plate, status, fine, time, evidence, video))

    conn.commit()
    conn.close()


def get_all_records():
    conn = sqlite3.connect("data.db")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("SELECT * FROM records ORDER BY id DESC")
    rows = cur.fetchall()

    data = []
    for r in rows:
        data.append(dict(r))

    conn.close()
    return data