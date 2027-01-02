"""Curriculum registry, prerequisite DAG, content integrity, and code example validator."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict, deque
from pathlib import Path

from pydantic import ValidationError

from app.schemas.learning_content import (
    ConceptContentSchema,
    CurriculumRegistrySchema,
    ProgrammingExampleSchema,
)


class ContentValidationError(Exception):
    """Raised when curriculum registry, prerequisite DAG, or content validation fails."""


def _safe_resolve_under(base_dir: Path, relative_path: Path) -> Path:
    base_resolved = base_dir.resolve()
    target = (base_resolved / relative_path).resolve()
    if base_resolved not in target.parents and target != base_resolved:
        raise ContentValidationError(f"Unsafe path traversal detected: {relative_path}")
    return target


def load_registry(content_root: Path) -> CurriculumRegistrySchema:
    registry_path = _safe_resolve_under(content_root, Path("curriculum/modules.json"))
    if not registry_path.exists():
        raise ContentValidationError(f"Missing curriculum registry: {registry_path}")
    try:
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
        return CurriculumRegistrySchema.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ContentValidationError(f"Invalid curriculum registry: {exc}") from exc


def validate_curriculum(
    content_root: Path,
    *,
    strict_release: bool = False,
    expected_module_count: int = 12,
    expected_concept_count: int = 50,
) -> tuple[CurriculumRegistrySchema, list[ConceptContentSchema]]:
    """Validate curriculum registry, prerequisite DAG, and authored concept JSON files."""
    registry = load_registry(content_root)

    if len(registry.modules) != expected_module_count:
        raise ContentValidationError(
            f"Expected {expected_module_count} modules, found {len(registry.modules)}"
        )
    if len(registry.concepts) != expected_concept_count:
        raise ContentValidationError(
            f"Expected {expected_concept_count} concepts, found {len(registry.concepts)}"
        )

    module_ids: set[str] = set()
    module_slugs: set[str] = set()
    for mod in registry.modules:
        if mod.id in module_ids:
            raise ContentValidationError(f"Duplicate module id: {mod.id}")
        if mod.slug in module_slugs:
            raise ContentValidationError(f"Duplicate module slug: {mod.slug}")
        module_ids.add(mod.id)
        module_slugs.add(mod.slug)

    concept_ids: set[str] = set()
    concept_by_slug: dict[str, object] = {}
    topo_orders: set[int] = set()

    for concept in registry.concepts:
        if concept.id in concept_ids:
            raise ContentValidationError(f"Duplicate concept id: {concept.id}")
        if concept.slug in concept_by_slug:
            raise ContentValidationError(f"Duplicate concept slug: {concept.slug}")
        if concept.module_slug not in module_slugs:
            raise ContentValidationError(
                f"Concept '{concept.slug}' references unknown module '{concept.module_slug}'"
            )
        if concept.topological_order in topo_orders:
            raise ContentValidationError(
                f"Duplicate topological_order {concept.topological_order} on '{concept.slug}'"
            )
        concept_ids.add(concept.id)
        concept_by_slug[concept.slug] = concept
        topo_orders.add(concept.topological_order)

    # Validate prerequisite graph (missing, self-ref, cycles, topological order, reachability)
    dependents: dict[str, list[str]] = defaultdict(list)
    in_degree: dict[str, int] = {slug: 0 for slug in concept_by_slug}

    for concept in registry.concepts:
        for prereq in concept.prerequisites:
            if prereq == concept.slug:
                raise ContentValidationError(
                    f"Self-referencing prerequisite on concept '{concept.slug}'"
                )
            if prereq not in concept_by_slug:
                raise ContentValidationError(
                    f"Concept '{concept.slug}' references missing prerequisite '{prereq}'"
                )
            prereq_obj = concept_by_slug[prereq]
            if prereq_obj.topological_order >= concept.topological_order:  # type: ignore[attr-defined]
                raise ContentValidationError(
                    f"Invalid topological order: prerequisite '{prereq}' "
                    f"({prereq_obj.topological_order}) must precede '{concept.slug}' "  # type: ignore[attr-defined]
                    f"({concept.topological_order})"
                )
            dependents[prereq].append(concept.slug)
            in_degree[concept.slug] += 1

    queue = deque([slug for slug, deg in in_degree.items() if deg == 0])
    if not queue:
        raise ContentValidationError("Prerequisite graph has no root concepts (cycle detected)")

    visited: set[str] = set()
    while queue:
        current = queue.popleft()
        visited.add(current)
        for nxt in dependents[current]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(visited) != len(concept_by_slug):
        unvisited = sorted(set(concept_by_slug) - visited)
        raise ContentValidationError(
            f"Circular dependency or unreachable concepts detected: {unvisited}"
        )

    # Validate authored concept JSON files
    authored_contents: list[ConceptContentSchema] = []
    for concept in registry.concepts:
        concept_rel = Path("concepts") / concept.module_slug / f"{concept.slug}.json"
        concept_path = _safe_resolve_under(content_root, concept_rel)

        if concept.availability == "pending":
            if strict_release:
                raise ContentValidationError(
                    f"Strict release mode failed: concept '{concept.slug}' is still pending"
                )
            if concept_path.exists():
                raise ContentValidationError(
                    f"Concept '{concept.slug}' is marked pending but content file exists"
                )
            continue

        if not concept_path.exists():
            raise ContentValidationError(
                f"Concept '{concept.slug}' ({concept.availability}) is missing {concept_rel}"
            )

        try:
            raw_content = json.loads(concept_path.read_text(encoding="utf-8"))
            parsed = ConceptContentSchema.model_validate(raw_content)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise ContentValidationError(
                f"Invalid content in '{concept_rel}': {exc}"
            ) from exc

        if parsed.id != concept.id or parsed.slug != concept.slug:
            raise ContentValidationError(
                f"Content identity mismatch in '{concept_rel}' against registry"
            )
        if parsed.module_slug != concept.module_slug:
            raise ContentValidationError(
                f"Module mismatch in '{concept_rel}': {parsed.module_slug} != {concept.module_slug}"
            )
        if parsed.content_version != concept.content_version:
            raise ContentValidationError(
                f"Version mismatch in '{concept_rel}': "
                f"{parsed.content_version} != {concept.content_version}"
            )
        if parsed.prerequisites != concept.prerequisites:
            raise ContentValidationError(
                f"Prerequisite mismatch in '{concept_rel}' against registry"
            )
        if parsed.previous_slug and parsed.previous_slug not in concept_by_slug:
            raise ContentValidationError(
                f"Broken previous_slug '{parsed.previous_slug}' in '{concept.slug}'"
            )
        if parsed.next_slug and parsed.next_slug not in concept_by_slug:
            raise ContentValidationError(
                f"Broken next_slug '{parsed.next_slug}' in '{concept.slug}'"
            )
        authored_contents.append(parsed)

    return registry, authored_contents


def _run_subprocess(
    cmd: list[str], *, cwd: Path, stdin_data: str = "", timeout_seconds: float = 5.0
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        input=stdin_data,
        text=True,
        capture_output=True,
        timeout=timeout_seconds,
        shell=False,
        check=False,
    )


def verify_programming_example(
    example: ProgrammingExampleSchema,
    *,
    concept_slug: str,
    timeout_seconds: float = 5.0,
) -> None:
    """Compile (if compiled) and execute a trusted curriculum example in an isolated tempdir."""
    if example.execution_kind != "executable":
        return

    tool_map = {
        "c": "gcc",
        "cpp": "g++",
        "java": "javac",
        "python": sys.executable,
    }
    tool = tool_map[example.language]
    if example.language != "python" and shutil.which(tool) is None:
        raise ContentValidationError(
            f"Required compiler '{tool}' for {example.language} is not installed"
        )

    with tempfile.TemporaryDirectory(prefix=f"dsa-val-{concept_slug}-") as tmpdir_str:
        tmpdir = Path(tmpdir_str)
        run_cmd: list[str]

        if example.language == "c":
            src = tmpdir / "main.c"
            exe = tmpdir / "main.out"
            src.write_text(example.source_code, encoding="utf-8")
            comp = _run_subprocess(
                ["gcc", "-std=c11", "-Wall", "-Wextra", str(src), "-o", str(exe)],
                cwd=tmpdir,
                timeout_seconds=timeout_seconds,
            )
            if comp.returncode != 0:
                raise ContentValidationError(
                    f"C compilation failed for '{concept_slug}': {comp.stderr}"
                )
            run_cmd = [str(exe)]
        elif example.language == "cpp":
            src = tmpdir / "main.cpp"
            exe = tmpdir / "main.out"
            src.write_text(example.source_code, encoding="utf-8")
            comp = _run_subprocess(
                ["g++", "-std=c++17", "-Wall", "-Wextra", str(src), "-o", str(exe)],
                cwd=tmpdir,
                timeout_seconds=timeout_seconds,
            )
            if comp.returncode != 0:
                raise ContentValidationError(
                    f"C++ compilation failed for '{concept_slug}': {comp.stderr}"
                )
            run_cmd = [str(exe)]
        elif example.language == "java":
            cls_name = example.class_name or "Main"
            src = tmpdir / f"{cls_name}.java"
            src.write_text(example.source_code, encoding="utf-8")
            comp = _run_subprocess(
                ["javac", str(src)],
                cwd=tmpdir,
                timeout_seconds=timeout_seconds,
            )
            if comp.returncode != 0:
                raise ContentValidationError(
                    f"Java compilation failed for '{concept_slug}': {comp.stderr}"
                )
            run_cmd = ["java", "-cp", str(tmpdir), cls_name]
        else:
            src = tmpdir / "main.py"
            src.write_text(example.source_code, encoding="utf-8")
            run_cmd = [sys.executable, str(src)]

        cases = [
            ("sample", example.sample_input, example.expected_output),
            *[(ec.label, ec.sample_input, ec.expected_output) for ec in example.edge_cases],
        ]
        for label, stdin_val, expected in cases:
            try:
                res = _run_subprocess(
                    run_cmd, cwd=tmpdir, stdin_data=stdin_val, timeout_seconds=timeout_seconds
                )
            except subprocess.TimeoutExpired as exc:
                raise ContentValidationError(
                    f"{example.language} execution timed out on '{concept_slug}' ({label})"
                ) from exc
            if res.returncode != 0:
                raise ContentValidationError(
                    f"{example.language} runtime error on '{concept_slug}' ({label}): {res.stderr}"
                )
            actual = res.stdout.strip().replace("\r\n", "\n")
            exp = expected.strip().replace("\r\n", "\n")
            if actual != exp:
                raise ContentValidationError(
                    f"{example.language} output mismatch on '{concept_slug}' ({label}): "
                    f"expected {exp!r}, got {actual!r}"
                )


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate DSA VIRTUAL LAB curriculum content")
    parser.add_argument(
        "--content-root",
        default=str(Path(__file__).resolve().parents[2] / "content"),
        help="Path to content/ directory",
    )
    parser.add_argument(
        "--strict-release",
        action="store_true",
        help="Fail if any concept is still marked pending",
    )
    parser.add_argument(
        "--verify-code",
        action="store_true",
        help="Compile and execute all authored executable examples",
    )
    parser.add_argument(
        "--languages",
        default="c,cpp,java,python",
        help="Comma-separated languages to verify when --verify-code is set",
    )
    args = parser.parse_args()

    root = Path(args.content_root)
    registry, authored = validate_curriculum(root, strict_release=args.strict_release)
    print(
        f"Curriculum valid: {len(registry.modules)} modules, "
        f"{len(registry.concepts)} concepts ({len(authored)} authored)."
    )

    if args.verify_code:
        selected = {lang.strip() for lang in args.languages.split(",") if lang.strip()}
        verified_count = 0
        for concept in authored:
            for ex in concept.examples:
                if ex.language in selected and ex.execution_kind == "executable":
                    verify_programming_example(ex, concept_slug=concept.slug)
                    verified_count += 1
        print(f"Verified {verified_count} executable example(s) across {sorted(selected)}.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
