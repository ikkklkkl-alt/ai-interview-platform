from datetime import datetime,timezone

def init_db(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS rounds (
            round_id INTEGER PRIMARY KEY,
            saved_at TEXT NOT NULL)
        """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS answers(
            round_id INTEGER NOT NULL REFERENCES rounds(round_id),
            question_no INTEGER NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            PRIMARY KEY (round_id,question_no)
            )
        """)

def save_round(db,answers):
    saved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db:
        cursor = db.execute("INSERT INTO rounds (saved_at) VALUES (?)",(saved_at,))
        round_id = cursor.lastrowid

        for question_no, item in enumerate(answers,start=1):
            db.execute(
                "INSERT INTO answers (round_id,question_no,question,answer) VALUES (?,?,?,?)",
                (round_id,question_no,item["question"],item["answer"]),
            )

    return {"round_id": round_id, "saved_at": saved_at}

def load_round(db,round_id):
    sql = """
        SELECT question_no,question,answer
        FROM answers
        WHERE round_id = ?
        ORDER BY question_no
    """
    return db.execute(sql,(round_id,)).fetchall()

def load_saved_at(db,round_id):
    sql = """
        SELECT saved_at FROM rounds
        WHERE round_id = ?"""

    row = db.execute(sql,(round_id,)).fetchone()

    if row is None:
        return None
    return row[0]