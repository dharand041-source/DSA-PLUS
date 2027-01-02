from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SupportedLanguage = Literal["c", "cpp", "java", "python"]
DifficultyLevel = Literal["beginner", "intermediate", "advanced"]
ContentAvailability = Literal["pending", "authored", "validated", "ready_for_publication"]

_SEMVER_PATTERN = r"^\d+\.\d+\.\d+$"
_SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class StrictContentBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RequirementApplicabilitySchema(StrictContentBase):
    requires_theory: bool = True
    requires_visualization: bool = True
    requires_coding_practice: bool = True
    requires_quiz: bool = True
    requires_viva: bool = True


class ModuleDefinitionSchema(StrictContentBase):
    id: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    slug: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=500)
    order_index: int = Field(ge=1)


class ConceptRegistryEntrySchema(StrictContentBase):
    id: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    slug: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    title: str = Field(min_length=3, max_length=120)
    module_slug: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    difficulty: DifficultyLevel
    module_order: int = Field(ge=1)
    topological_order: int = Field(ge=1)
    prerequisites: list[str] = Field(default_factory=list)
    content_version: str = Field(pattern=_SEMVER_PATTERN)
    availability: ContentAvailability
    is_theoretical: bool = False
    applicability: RequirementApplicabilitySchema


class CurriculumRegistrySchema(StrictContentBase):
    curriculum_version: str = Field(pattern=_SEMVER_PATTERN)
    reference_source: str = Field(min_length=3, max_length=200)
    modules: list[ModuleDefinitionSchema]
    concepts: list[ConceptRegistryEntrySchema]


class ExampleEdgeCaseSchema(StrictContentBase):
    label: str = Field(min_length=2, max_length=120)
    sample_input: str = Field(max_length=2000)
    expected_output: str = Field(min_length=1, max_length=2000)


class ProgrammingExampleSchema(StrictContentBase):
    language: SupportedLanguage
    execution_kind: Literal["executable", "illustrative"] = "executable"
    class_name: str | None = Field(default=None, max_length=64)
    source_code: str = Field(min_length=10, max_length=20000)
    sample_input: str = Field(default="", max_length=2000)
    expected_output: str = Field(default="", max_length=2000)
    assumptions: list[str] = Field(default_factory=list)
    edge_cases: list[ExampleEdgeCaseSchema] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_executable_requirements(self) -> "ProgrammingExampleSchema":
        if self.execution_kind == "executable" and not self.expected_output.strip():
            raise ValueError("Executable programming examples must define expected_output")
        if self.language == "java" and self.execution_kind == "executable" and not self.class_name:
            raise ValueError("Executable Java examples must specify class_name")
        return self


class DryRunStepSchema(StrictContentBase):
    step: int = Field(ge=1)
    state: str = Field(min_length=2, max_length=300)
    explanation: str = Field(min_length=5, max_length=500)


class ComplexityAnalysisSchema(StrictContentBase):
    best_time: str = Field(min_length=2, max_length=100)
    average_time: str = Field(min_length=2, max_length=100)
    worst_time: str = Field(min_length=2, max_length=100)
    auxiliary_space: str = Field(min_length=2, max_length=100)
    notes: str | None = Field(default=None, max_length=500)


class PracticeExerciseSchema(StrictContentBase):
    title: str = Field(min_length=3, max_length=160)
    prompt: str = Field(min_length=10, max_length=1000)
    hint: str = Field(min_length=5, max_length=500)


class FutureIntegrationRefSchema(StrictContentBase):
    ref_id: str = Field(min_length=3, max_length=80)
    status: Literal["planned"] = "planned"
    target_milestone: int = Field(ge=6, le=12)
    notes: str = Field(min_length=5, max_length=300)


class ConceptContentSchema(StrictContentBase):
    id: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    slug: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    title: str = Field(min_length=3, max_length=120)
    module_slug: str = Field(min_length=2, max_length=64, pattern=_SLUG_PATTERN)
    difficulty: DifficultyLevel
    prerequisites: list[str] = Field(default_factory=list)
    content_version: str = Field(pattern=_SEMVER_PATTERN)
    is_theoretical: bool = False
    previous_slug: str | None = Field(default=None, pattern=_SLUG_PATTERN)
    next_slug: str | None = Field(default=None, pattern=_SLUG_PATTERN)

    learning_objectives: list[str] = Field(min_length=2)
    introduction: str = Field(min_length=30, max_length=3000)
    real_world_examples: list[str] = Field(min_length=1)
    working_principle: str = Field(min_length=20, max_length=3000)

    algorithm_explanation: str | None = Field(default=None, max_length=4000)
    pseudocode: str | None = Field(default=None, max_length=4000)
    examples: list[ProgrammingExampleSchema] = Field(default_factory=list)
    dry_run: list[DryRunStepSchema] = Field(default_factory=list)
    complexity: ComplexityAnalysisSchema | None = None

    advantages: list[str] = Field(min_length=1)
    limitations: list[str] = Field(min_length=1)
    common_mistakes: list[str] = Field(min_length=1)
    practice_exercises: list[PracticeExerciseSchema] = Field(min_length=1)

    quiz_ref: FutureIntegrationRefSchema
    visualization_ref: FutureIntegrationRefSchema | None = None
    code_mentor_ref: FutureIntegrationRefSchema | None = None
    viva_ref: FutureIntegrationRefSchema

    @field_validator(
        "learning_objectives",
        "real_world_examples",
        "advantages",
        "limitations",
        "common_mistakes",
    )
    @classmethod
    def check_non_empty_items(cls, items: list[str]) -> list[str]:
        for item in items:
            if not item.strip():
                raise ValueError("List items cannot be blank")
        return items

    @model_validator(mode="after")
    def validate_applicability(self) -> "ConceptContentSchema":
        if not self.is_theoretical:
            if not self.algorithm_explanation or not self.pseudocode:
                raise ValueError(
                    f"Non-theoretical concept '{self.slug}' requires "
                    "algorithm_explanation and pseudocode"
                )
            if not self.dry_run:
                raise ValueError(f"Non-theoretical concept '{self.slug}' requires dry_run steps")
            if self.complexity is None:
                raise ValueError(
                    f"Non-theoretical concept '{self.slug}' requires complexity analysis"
                )
            langs = {ex.language for ex in self.examples}
            required_langs = {"c", "cpp", "java", "python"}
            if not required_langs.issubset(langs):
                missing = sorted(required_langs - langs)
                raise ValueError(
                    f"Non-theoretical concept '{self.slug}' is missing examples for: {missing}"
                )
        return self
