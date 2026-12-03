from fastapi.testclient import TestClient
from app import main as api
from contextlib import closing
from app.answer_store import init_db,load_round

import pytest
import sqlite3

def test_save_round_with_one_answer(tmp_path,monkeypatch):
    answers = [
        {"question": "怎样接收文件？","answer": ""},
        {"question": "怎样判断空文件？","answer": "检查字节数"},
        {"question": "怎样测试文件大小限制？","answer": ""},
    ]

    path = tmp_path / "rounds.sqlite3"
    monkeypatch.setattr(api,"DB_PATH",path)

    with TestClient(api.app) as client:
        response = client.post("/rounds",json={"answers": answers})

    assert response.status_code == 201
    round_id = response.json()["round_id"]

    with closing(sqlite3.connect(path)) as db:
        rows = load_round(db,round_id)

    assert rows == [
        (1, "怎样接收文件？", ""),
        (2, "怎样判断空文件？", "检查字节数"),
        (3, "怎样测试文件大小限制？", ""),
    ]

def test_reject_round_without_answers(tmp_path,monkeypatch):
    answers = [
        {"question": "怎样接收文件？","answer": ""},
        {"question": "怎样判断空文件？","answer": " "},
        {"question": "怎样测试文件大小限制？","answer": "\n"},
    ]

    path = tmp_path / "rounds.sqlite3"
    with closing(sqlite3.connect(path)) as db:
        init_db(db)

    monkeypatch.setattr(api,"DB_PATH",path)

    with TestClient(api.app) as client:
        response = client.post("/rounds",json={"answers": answers})

    assert response.status_code == 422
    assert "请至少回答一道题再保存" in response.json()["detail"][0]["msg"]

    with closing(sqlite3.connect(path)) as db:
        count = db.execute("SELECT COUNT(*) FROM rounds").fetchone()[0]

    assert count == 0

@pytest.mark.parametrize("count,expected_error",[(2,"too_short"),(4,"too_long")])
def test_reject_wrong_answer_count(tmp_path,monkeypatch,count,expected_error):
    monkeypatch.setattr(api,"DB_PATH",tmp_path / "round.sqlite3")
    answers = [
        {"question": f"第{i + 1}题","answer": "有内容"}
        for i in range(count)
    ]

    with TestClient(api.app) as client:
        response = client.post("/rounds",json={"answers": answers})

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == expected_error

def test_get_missing_round(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"DB_PATH",tmp_path / "round.sqlite3")

    with TestClient(api.app) as client:
        response = client.get("/rounds/3")

    assert response.status_code == 404
    assert response.json()["detail"] == "轮次不存在"

def test_get_round_by_id(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"DB_PATH",tmp_path / "round.sqlite3")
    answers = [
        {"question": "怎样接收文件？","answer": ""},
        {"question": "怎样判断空文件？","answer": "检查文件名"},
        {"question": "怎样测试文件大小限制？","answer": ""},
    ]

    with TestClient(api.app) as client:
        first = client.post("/rounds",json={"answers": answers})
        assert first.status_code == 201
        saved = first.json()

        answers[1]["answer"] = "检查读到的字节数"
        second = client.post("/rounds",json={"answers": answers})
        assert second.status_code == 201

        detail = client.get(f"/rounds/{saved['round_id']}")
        assert detail.status_code == 200

        body = detail.json()
        assert body["round_id"] == saved["round_id"]
        assert body["saved_at"] == saved["saved_at"]
        rows = body["answers"]
        assert [row["question_no"] for row in rows] == [1, 2, 3]
        assert [row["question"] for row in rows] == [item["question"] for item in answers]
        assert [row["answer"] for row in rows] == ["", "检查文件名", ""]