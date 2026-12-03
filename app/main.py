from typing import Annotated
from fastapi import FastAPI,Query,HTTPException,UploadFile

from pydantic import BaseModel,Field,ValidationError,field_validator,model_validator
from scripts.structured_question import InterviewQuestion,parse_question_content
from app.resume_text import decode_resume_text


from app.resume_extraction import (
    ResumeExtractionError,
    extract_resume_profile,
)
from app.resume_profile import ResumeProfile

from app.question_generation import (
    GeneratedQuestionSet,
    QuestionGenerationError,
    QuestionGenerationRequest,
    generate_questions
)

from pathlib import Path
from fastapi.responses import FileResponse

from contextlib import closing
from app.answer_store import init_db,save_round,load_saved_at,load_round

import json
import sqlite3

app = FastAPI()

@app.get("/health",status_code=200)


async def root():
    return {"status":"ok"}

directions = [
  {"code": "python-backend", "name": "Python 后端开发"},
  {"code": "frontend", "name": "前端开发"},
  {"code": "ai-application", "name": "AI 应用开发"}
]

@app.get("/interview-directions",status_code=200)
def list_interview_directions(limit: Annotated[int,Query(ge=1,le=10)] = 3):
    return directions[:limit]

class QuestionPreviewRequest(BaseModel):
    content: str = Field(min_length=1)

@app.post("/questions/preview",response_model=InterviewQuestion)
def preview_question(payload: QuestionPreviewRequest):
    try:
        return parse_question_content(payload.content)
    except json.JSONDecodeError:
        raise HTTPException(status_code=422,detail="题目正文不是有效的 JSON",) from None
    except ValidationError:
        raise HTTPException(status_code=422,detail="题目字段不符合规则")

@app.post("/resumes/preview")
async def preview_resume(file: UploadFile):
    filename = file.filename or ""
    if not filename.lower().endswith((".txt",".md")):
        raise HTTPException(status_code=415,detail="只支持 TXT 或 Markdown文件")
    limit = 256 * 1024
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(status_code=413,detail="简历文件太大")
    try:
        text = decode_resume_text(raw)
    except UnicodeDecodeError:
        raise HTTPException(status_code=422,detail="请使用 UTF-8 编码保存简历") from None
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc))
    return {"filename": file.filename,"text": text}

class ResumeExtractionRequest(BaseModel):
    text: str = Field(min_length=1)

    @field_validator("text")
    @classmethod
    def validate_non_blank_text(cls,value: str) -> str:
        if not value.strip():
            raise ValueError("简历正文不能为空")
        return value

@app.post("/resumes/extract",response_model=ResumeProfile)
def extract_resume(payload: ResumeExtractionRequest):
    try:
        result = extract_resume_profile(payload.text)

    except ResumeExtractionError:
        raise HTTPException(
            status_code=503,
            detail="简历画像提取暂时不可用，请稍后重试",
        ) from None

    return result.profile


@app.get("/")
def resume_page():
    page = Path(__file__).parent / "static" / "index.html"

    return FileResponse(page)

@app.post("/questions/generate",response_model=GeneratedQuestionSet)
def generate_interview_questions(payload: QuestionGenerationRequest):
    try:
        return generate_questions(payload.profile)
    except QuestionGenerationError:
        raise HTTPException(
            status_code=503,
            detail="面试题生成暂时不可用，请稍后重试",
        ) from None

class RoundAnswer(BaseModel):
    question: str = Field(min_length=1)
    answer: str

class NumberedAnswer(RoundAnswer):
    question_no: int

class SaveRoundRequest(BaseModel):
    answers: list[RoundAnswer] = Field(min_length=3,max_length=3)

    @model_validator(mode="after")

    def require_answer(self):
        if not any(item.answer.strip() for item in self.answers):
            raise ValueError("请至少回答一道题再保存")

        return self

class SavedRound(BaseModel):
    round_id: int
    saved_at: str

class RoundDetail(SavedRound):
    answers: list[NumberedAnswer]

DB_PATH = Path(__file__).resolve().parent.parent / "interviews.sqlite3"

@app.post("/rounds",response_model=SavedRound,status_code=201)
def create_round(payload: SaveRoundRequest):
    answers = payload.model_dump()["answers"]
    with closing(sqlite3.connect(DB_PATH)) as db:
        init_db(db)

        return save_round(db,answers)

@app.get("/rounds/{round_id}",response_model=RoundDetail)
def get_round(round_id: int):
    with closing(sqlite3.connect(DB_PATH)) as db:
        init_db(db)
        saved_at = load_saved_at(db,round_id)
        if saved_at is None:
            raise HTTPException(status_code=404,detail="轮次不存在")
        rows = load_round(db,round_id)
        answers = []
        for question_no,question,answer in rows:
            item = NumberedAnswer(question_no=question_no,question=question,answer=answer)
            answers.append(item)

        return RoundDetail(round_id=round_id,saved_at=saved_at,answers=answers)