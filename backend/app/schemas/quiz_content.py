from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.learning_content import DifficultyLevel

_SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
_KEY_PATTERN = r"^[a-z]{2,4}-\d{2}$"
_OPT_ID_PATTERN = r"^opt-[1-4]$"

QuestionCategory = Literal[
    "concept",
    "real_world",
    "algorithm",
    "operations",
    "output",
    "dry_run",
    "complexity",
    "edge_case",
    "mistakes",
]


class StrictQuizBankBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class QuizBankOptionSchema(StrictQuizBankBase):
    option_id: str = Field(pattern=_OPT_ID_PATTERN)
    text: str = Field(min_length=1, max_length=500)


class QuizBankQuestionSchema(StrictQuizBankBase):
    stable_key: str = Field(min_length=4, max_length=32, pattern=_KEY_PATTERN)
    prompt: str = Field(min_length=10, max_length=1000)
    options: list[QuizBankOptionSchema] = Field(min_length=4, max_length=4)
    correct_option_id: str = Field(pattern=_OPT_ID_PATTERN)
    explanation: str = Field(min_length=10, max_length=1000)
    difficulty: DifficultyLevel
    category: QuestionCategory

    @model_validator(mode="after")
    def validate_options_and_answer(self) -> "QuizBankQuestionSchema":
        opt_ids = [opt.option_id for opt in self.options]
        if len(set(opt_ids)) != 4:
            raise ValueError(f"Question '{self.stable_key}' must have 4 distinct option_ids")
        opt_texts = [opt.text.casefold() for opt in self.options]
        if len(set(opt_texts)) != 4:
            raise ValueError(f"Question '{self.stable_key}' must have 4 distinct option texts")
        if self.correct_option_id not in opt_ids:
            raise ValueError(
                f"Question '{self.stable_key}' correct_option_id '{self.correct_option_id}' "
                "does not match any option_id"
            )
        return self


class QuizBankFileSchema(StrictQuizBankBase):
    concept_slug: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    module_slug: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    version_number: int = Field(ge=1)
    passing_score_percent: int = Field(default=70, ge=70, le=70)
    questions: list[QuizBankQuestionSchema] = Field(min_length=10, max_length=10)

    @field_validator("questions")
    @classmethod
    def check_unique_keys_and_prompts(
        cls, items: list[QuizBankQuestionSchema]
    ) -> list[QuizBankQuestionSchema]:
        keys = [q.stable_key for q in items]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate question stable_key within concept quiz bank")
        prompts = [q.prompt.casefold() for q in items]
        if len(set(prompts)) != len(prompts):
            raise ValueError("Duplicate question prompt within concept quiz bank")
        return items
