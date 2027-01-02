import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas.learning_content import ConceptContentSchema, ProgrammingExampleSchema
from scripts.validate_content import (
    ContentValidationError,
    _safe_resolve_under,
    validate_curriculum,
    verify_programming_example,
)


def _make_example(lang: str, code: str, expected: str = "OK") -> dict:
    item: dict = {
        "language": lang,
        "execution_kind": "executable",
        "source_code": code,
        "sample_input": "",
        "expected_output": expected,
        "assumptions": ["Standard library available"],
        "edge_cases": [],
    }
    if lang == "java":
        item["class_name"] = "Main"
    return item


def _make_concept_payload(
    slug: str,
    *,
    module_slug: str = "dsa-foundations",
    is_theoretical: bool = False,
    prerequisites: list[str] | None = None,
) -> dict:
    payload: dict = {
        "id": slug,
        "slug": slug,
        "title": slug.replace("-", " ").title(),
        "module_slug": module_slug,
        "difficulty": "beginner",
        "prerequisites": prerequisites or [],
        "content_version": "1.0.0",
        "is_theoretical": is_theoretical,
        "previous_slug": None,
        "next_slug": None,
        "learning_objectives": ["Understand core concept", "Apply safely"],
        "introduction": "This is a clear beginner introduction explaining the concept in detail.",
        "real_world_examples": ["Library catalog indexing"],
        "working_principle": "Data is organized systematically to support efficient operations.",
        "advantages": ["Clear structure"],
        "limitations": ["Requires careful bounds handling"],
        "common_mistakes": ["Off-by-one indexing"],
        "practice_exercises": [
            {
                "title": "Trace Example",
                "prompt": "Trace the operation step by step on a small input.",
                "hint": "Check index boundaries carefully.",
            }
        ],
        "quiz_ref": {
            "ref_id": f"quiz:{slug}",
            "status": "planned",
            "target_milestone": 6,
            "notes": "10-question assessment bank in Phase 6.7",
        },
        "viva_ref": {
            "ref_id": f"viva:{slug}",
            "status": "planned",
            "target_milestone": 10,
            "notes": "Viva questions in Milestone 10",
        },
    }
    if not is_theoretical:
        payload["algorithm_explanation"] = "Iterate through elements sequentially."
        payload["pseudocode"] = "FOR i = 0 TO n - 1: PRINT A[i]"
        payload["dry_run"] = [
            {"step": 1, "state": "i=0", "explanation": "Visit first element"}
        ]
        payload["complexity"] = {
            "best_time": "O(1)",
            "average_time": "O(n)",
            "worst_time": "O(n)",
            "auxiliary_space": "O(1)",
        }
        payload["examples"] = [
            _make_example("c", '#include <stdio.h>\nint main(void){printf("OK");return 0;}'),
            _make_example("cpp", '#include <iostream>\nint main(){std::cout<<"OK";return 0;}'),
            _make_example(
                "java",
                'public class Main{public static void main(String[] a){System.out.print("OK");}}',
            ),
            _make_example("python", 'print("OK", end="")'),
        ]
    return payload


def _build_minimal_registry(
    tmp_path: Path,
    *,
    modules: list[dict] | None = None,
    concepts: list[dict] | None = None,
) -> Path:
    root = tmp_path / "content"
    (root / "curriculum").mkdir(parents=True)
    mods = modules or [
        {
            "id": "m1",
            "slug": "dsa-foundations",
            "title": "DSA Foundations",
            "description": "Foundational data structures and algorithm concepts.",
            "order_index": 1,
        }
    ]
    cons = concepts or [
        {
            "id": "intro",
            "slug": "intro",
            "title": "Introduction",
            "module_slug": "dsa-foundations",
            "difficulty": "beginner",
            "module_order": 1,
            "topological_order": 1,
            "prerequisites": [],
            "content_version": "1.0.0",
            "availability": "authored",
            "is_theoretical": True,
            "applicability": {
                "requires_theory": True,
                "requires_visualization": False,
                "requires_coding_practice": False,
                "requires_quiz": True,
                "requires_viva": True,
            },
        }
    ]
    (root / "curriculum" / "modules.json").write_text(
        json.dumps(
            {
                "curriculum_version": "1.0.0",
                "reference_source": "SWE180",
                "modules": mods,
                "concepts": cons,
            }
        ),
        encoding="utf-8",
    )
    return root


def test_valid_partial_and_strict_release_validation(tmp_path: Path) -> None:
    root = _build_minimal_registry(
        tmp_path,
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "authored",
                "is_theoretical": True,
                "applicability": {
                    "requires_visualization": False,
                    "requires_coding_practice": False,
                },
            },
            {
                "id": "c2",
                "slug": "c2",
                "title": "Concept Two",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 2,
                "topological_order": 2,
                "prerequisites": ["c1"],
                "content_version": "1.0.0",
                "availability": "pending",
                "is_theoretical": False,
                "applicability": {},
            },
        ],
    )
    c1_dir = root / "concepts" / "dsa-foundations"
    c1_dir.mkdir(parents=True)
    (c1_dir / "c1.json").write_text(
        json.dumps(
            {**_make_concept_payload("c1", is_theoretical=True), "title": "Concept One"}
        ),
        encoding="utf-8",
    )

    reg, authored = validate_curriculum(
        root, strict_release=False, expected_module_count=1, expected_concept_count=2
    )
    assert len(reg.concepts) == 2
    assert len(authored) == 1

    with pytest.raises(ContentValidationError, match="still pending"):
        validate_curriculum(
            root, strict_release=True, expected_module_count=1, expected_concept_count=2
        )


def test_registry_rejects_duplicates_bad_module_and_graph_errors(tmp_path: Path) -> None:
    # Duplicate module id
    r1 = _build_minimal_registry(
        tmp_path / "d1",
        modules=[
            {
                "id": "m1",
                "slug": "mod-a",
                "title": "Mod A",
                "description": "Module A description text.",
                "order_index": 1,
            },
            {
                "id": "m1",
                "slug": "mod-b",
                "title": "Mod B",
                "description": "Module B description text.",
                "order_index": 2,
            },
        ],
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "mod-a",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            }
        ],
    )
    with pytest.raises(ContentValidationError, match="Duplicate module id"):
        validate_curriculum(r1, expected_module_count=2, expected_concept_count=1)

    # Self-referencing prerequisite
    r2 = _build_minimal_registry(
        tmp_path / "d2",
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": ["c1"],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            }
        ],
    )
    with pytest.raises(ContentValidationError, match="Self-referencing"):
        validate_curriculum(r2, expected_module_count=1, expected_concept_count=1)

    # Missing prerequisite
    r3 = _build_minimal_registry(
        tmp_path / "d3",
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": ["nonexistent"],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            }
        ],
    )
    with pytest.raises(ContentValidationError, match="missing prerequisite"):
        validate_curriculum(r3, expected_module_count=1, expected_concept_count=1)

    # Invalid topological order (prerequisite has higher topological_order)
    r4 = _build_minimal_registry(
        tmp_path / "d4",
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": ["c2"],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
            {
                "id": "c2",
                "slug": "c2",
                "title": "Concept Two",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 2,
                "topological_order": 2,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
        ],
    )
    with pytest.raises(ContentValidationError, match="Invalid topological order"):
        validate_curriculum(r4, expected_module_count=1, expected_concept_count=2)

    # Circular dependency (no root -> cycle)
    r5 = _build_minimal_registry(
        tmp_path / "d5",
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": ["c2"],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
            {
                "id": "c2",
                "slug": "c2",
                "title": "Concept Two",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 2,
                "topological_order": 2,
                "prerequisites": ["c1"],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
        ],
    )
    with pytest.raises(ContentValidationError, match="(topological|cycle)"):
        validate_curriculum(r5, expected_module_count=1, expected_concept_count=2)


def test_content_schema_and_path_traversal_and_execution_checks(tmp_path: Path) -> None:
    # Non-theoretical concept missing pseudocode fails schema validation
    bad_payload = _make_concept_payload("arr", is_theoretical=False)
    del bad_payload["pseudocode"]
    with pytest.raises(ValidationError):
        ConceptContentSchema.model_validate(bad_payload)

    # Unsafe path traversal rejected
    with pytest.raises(ContentValidationError, match="Unsafe path"):
        _safe_resolve_under(tmp_path, Path("../../etc/passwd"))

    # Python execution verification: passing, output mismatch, timeout, and tempdir cleanup
    ok_ex = ProgrammingExampleSchema.model_validate(
        _make_example("python", "n = int(input())\nprint(n * 2)", expected="10")
    )
    ok_ex.sample_input = "5\n"
    verify_programming_example(ok_ex, concept_slug="double-test")

    bad_out = ProgrammingExampleSchema.model_validate(
        _make_example("python", "print('WRONG')", expected="RIGHT")
    )
    with pytest.raises(ContentValidationError, match="output mismatch"):
        verify_programming_example(bad_out, concept_slug="mismatch-test")

    slow_ex = ProgrammingExampleSchema.model_validate(
        _make_example("python", "import time\ntime.sleep(2)\nprint('done')", expected="done")
    )
    with pytest.raises(ContentValidationError, match="timed out"):
        verify_programming_example(slow_ex, concept_slug="timeout-test", timeout_seconds=0.2)

    # Syntax / runtime error
    err_ex = ProgrammingExampleSchema.model_validate(
        _make_example("python", "def broken(:\n    pass", expected="ok")
    )
    with pytest.raises(ContentValidationError, match="runtime error"):
        verify_programming_example(err_ex, concept_slug="syntax-test")


def test_real_repository_curriculum_and_authored_content_valid() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    content_root = repo_root / "content"
    registry, authored = validate_curriculum(content_root, strict_release=True)
    assert len(registry.modules) == 12
    assert len(registry.concepts) == 50
    assert len(authored) == 50

    # Verify all Python examples in authored concepts execute cleanly
    for concept in authored:
        for ex in concept.examples:
            if ex.language == "python" and ex.execution_kind == "executable":
                verify_programming_example(ex, concept_slug=concept.slug)


def test_python_executable_available() -> None:
    assert Path(sys.executable).exists()


def test_remaining_22_matrix_cases(tmp_path: Path, monkeypatch) -> None:
    # 1. Duplicate concept id & duplicate slug & invalid module association
    r_dup_cid = _build_minimal_registry(
        tmp_path / "dc1",
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
            {
                "id": "c1",
                "slug": "c2",
                "title": "Concept Two",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 2,
                "topological_order": 2,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
        ],
    )
    with pytest.raises(ContentValidationError, match="Duplicate concept id"):
        validate_curriculum(r_dup_cid, expected_module_count=1, expected_concept_count=2)

    r_dup_slug = _build_minimal_registry(
        tmp_path / "dc2",
        concepts=[
            {
                "id": "c1",
                "slug": "same",
                "title": "Concept One",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
            {
                "id": "c2",
                "slug": "same",
                "title": "Concept Two",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 2,
                "topological_order": 2,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
        ],
    )
    with pytest.raises(ContentValidationError, match="Duplicate concept slug"):
        validate_curriculum(r_dup_slug, expected_module_count=1, expected_concept_count=2)

    r_bad_mod = _build_minimal_registry(
        tmp_path / "dm",
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "missing-mod",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            }
        ],
    )
    with pytest.raises(ContentValidationError, match="unknown module"):
        validate_curriculum(r_bad_mod, expected_module_count=1, expected_concept_count=1)

    # 2. Unreachable concept (root + 2-node cycle)
    r_unreach = _build_minimal_registry(
        tmp_path / "du",
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Root",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
            {
                "id": "c2",
                "slug": "c2",
                "title": "Cycle A",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 2,
                "topological_order": 2,
                "prerequisites": ["c3"],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
            {
                "id": "c3",
                "slug": "c3",
                "title": "Cycle B",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 3,
                "topological_order": 3,
                "prerequisites": ["c2"],
                "content_version": "1.0.0",
                "availability": "pending",
                "applicability": {},
            },
        ],
    )
    with pytest.raises(ContentValidationError, match="(Invalid topological|unreachable|cycle)"):
        validate_curriculum(r_unreach, expected_module_count=1, expected_concept_count=3)

    # 3. Invalid content version & availability state mismatch
    r_avail = _build_minimal_registry(
        tmp_path / "da",
        concepts=[
            {
                "id": "c1",
                "slug": "c1",
                "title": "Concept One",
                "module_slug": "dsa-foundations",
                "difficulty": "beginner",
                "module_order": 1,
                "topological_order": 1,
                "prerequisites": [],
                "content_version": "1.0.0",
                "availability": "authored",
                "is_theoretical": True,
                "applicability": {},
            }
        ],
    )
    with pytest.raises(ContentValidationError, match="missing"):
        validate_curriculum(r_avail, expected_module_count=1, expected_concept_count=1)

    with pytest.raises(ValidationError):
        ConceptContentSchema.model_validate(
            {**_make_concept_payload("c1", is_theoretical=True), "content_version": "v1"}
        )

    # 4. Invalid code example definitions (executable missing expected_output, Java missing class)
    with pytest.raises(ValidationError):
        ProgrammingExampleSchema.model_validate(
            {
                "language": "python",
                "execution_kind": "executable",
                "source_code": "print('hi')",
                "expected_output": "",
            }
        )
    with pytest.raises(ValidationError):
        ProgrammingExampleSchema.model_validate(
            {
                "language": "java",
                "execution_kind": "executable",
                "source_code": "public class A {}",
                "expected_output": "ok",
            }
        )

    # 5. Compilation failure handling & tempdir cleanup
    import subprocess as _sp

    created_dirs: list[Path] = []
    import tempfile as _tf

    orig_tempdir = _tf.TemporaryDirectory

    class SpyTempDir(orig_tempdir):  # type: ignore[misc]
        def __enter__(self):
            p = super().__enter__()
            created_dirs.append(Path(p))
            return p

    monkeypatch.setattr("scripts.validate_content.tempfile.TemporaryDirectory", SpyTempDir)
    monkeypatch.setattr("scripts.validate_content.shutil.which", lambda _t: "/usr/bin/gcc")
    monkeypatch.setattr(
        "scripts.validate_content._run_subprocess",
        lambda *_a, **_kw: _sp.CompletedProcess(
            args=["gcc"], returncode=1, stdout="", stderr="syntax error"
        ),
    )
    c_ex = ProgrammingExampleSchema.model_validate(
        _make_example("c", "int main(void){return 0;}")
    )
    with pytest.raises(ContentValidationError, match="compilation failed"):
        verify_programming_example(c_ex, concept_slug="bad-c")
    assert len(created_dirs) == 1
    assert not created_dirs[0].exists()
