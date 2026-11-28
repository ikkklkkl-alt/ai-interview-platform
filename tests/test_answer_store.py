import sqlite3
from contextlib import closing

from app.answer_store import init_db,load_round,save_round

def test_load_round_after_reopen(tmp_path):
    path = tmp_path / "answers.sqlite3"
    answers = [
        {"question": "怎样接收文件？","answer": ""},
        {"question": "怎样判断空文件？","answer": "检查字节数"},
        {"question": "怎样测试文件大小限制？","answer": ""},
    ]

    with closing(sqlite3.connect(path)) as db:
        init_db(db)
        saved = save_round(db,answers)

    with closing(sqlite3.connect(path)) as db:
        rows = load_round(db,saved["round_id"])

    assert rows == [
        (1, "怎样接收文件？", ""),
        (2, "怎样判断空文件？", "检查字节数"),
        (3, "怎样测试文件大小限制？", ""),
        ]

def test_load_round_by_id(tmp_path):
    path = tmp_path / "answers.sqlite3"
    answers = [
        {"question": "怎样接收文件？","answer": ""},
        {"question": "怎样判断空文件？","answer": "检查字节数"},
        {"question": "怎样测试文件大小限制？","answer": ""},
    ]

    with closing(sqlite3.connect(path)) as db:
        init_db(db)
        morning = save_round(db,answers)

        answers[1]["answer"] = "确认读到的字节数为零"
        afternoon = save_round(db,answers)

        morning_rows = load_round(db,morning["round_id"])
        afternoon_rows = load_round(db,afternoon["round_id"])

    assert morning["round_id"] != afternoon["round_id"]
    assert [row[2] for row in morning_rows] == ["", "检查字节数", ""]
    assert [row[2] for row in afternoon_rows] == ["", "确认读到的字节数为零", ""]