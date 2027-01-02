import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.learning import ConceptPrerequisiteLink


class StrictQuizInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class QuizOptionOut(BaseModel):
    option_id: str
    text: str


class StudentQuizQuestionOut(BaseModel):
    stable_key: str
    prompt: str
    options: list[QuizOptionOut]


class StudentQuizStartResponse(BaseModel):
    session_id: uuid.UUID
    concept_slug: str
    concept_title: str
    quiz_version_id: uuid.UUID
    version_number: int
    passing_score_percent: int
    question_count: int
    questions: list[StudentQuizQuestionOut]


class SubmittedAnswerItem(StrictQuizInput):
    question_key: str = Field(min_length=2, max_length=64)
    selected_option_id: str | None = Field(default=None, min_length=1, max_length=64)


class StudentQuizSubmitRequest(StrictQuizInput):
    session_id: uuid.UUID
    idempotency_key: str = Field(min_length=8, max_length=128)
    answers: list[SubmittedAnswerItem] = Field(min_length=0, max_length=20)

    @field_validator("idempotency_key")
    @classmethod
    def check_idempotency_key(cls, value: str) -> str:
        if not value:
            raise ValueError("idempotency_key cannot be blank")
        return value


class QuizQuestionFeedbackOut(BaseModel):
    question_key: str
    prompt: str
    options: list[QuizOptionOut]
    selected_option_id: str | None
    correct_option_id: str
    is_correct: bool
    explanation: str


class StudentQuizSubmitResponse(BaseModel):
    attempt_id: uuid.UUID
    concept_slug: str
    quiz_version_id: uuid.UUID
    version_number: int
    score_percent: int
    correct_count: int
    incorrect_count: int
    unanswered_count: int
    total_questions: int
    passed: bool
    passing_score_percent: int
    submitted_at: datetime
    feedback: list[QuizQuestionFeedbackOut]
    newly_unlocked_concepts: list[ConceptPrerequisiteLink] = Field(default_factory=list)


class StudentQuizAttemptSummary(BaseModel):
    attempt_id: uuid.UUID
    quiz_version_id: uuid.UUID
    version_number: int
    score_percent: int
    correct_count: int
    total_questions: int
    passed: bool
    submitted_at: datetime


class StudentQuizAttemptListResponse(BaseModel):
    concept_slug: str
    best_score_percent: int | None
    passed_any: bool
    total: int
    page: int
    page_size: int
    total_pages: int
    attempts: list[StudentQuizAttemptSummary]


class GuestQuizQuestionOut(BaseModel):
    stable_key: str
    prompt: str
    options: list[QuizOptionOut]
    correct_option_id: str
    explanation: str
    difficulty: str
    category: str


class GuestQuizResponse(BaseModel):
    mode: Literal["guest_practice"] = "guest_practice"
    concept_slug: str
    concept_title: str
    passing_score_percent: int
    question_count: int
    questions: list[GuestQuizQuestionOut]


class QuizSyncResult(BaseModel):
    dry_run: bool
    versions_created: int
    versions_unchanged: int
    questions_created: int
    total_concepts: int
    total_questions: int
