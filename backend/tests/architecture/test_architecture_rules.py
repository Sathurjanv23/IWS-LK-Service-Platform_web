"""AST-based architecture boundary, dependency-direction, cycle, and secret-safety tests."""

import ast
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[2] / "app"

_FORBIDDEN_IN_PURE_LAYERS = (
    "fastapi",
    "starlette",
    "pymongo",
    "bson",
    "app.infrastructure",
    "app.api",
    "app.routes",
    "app.database",
)


def _imported_modules(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    return imports


def test_domain_and_shared_layers_have_no_framework_or_infra_imports():
    pure_files = list((APP_DIR / "shared").glob("*.py"))
    for mod_dir in (APP_DIR / "modules").iterdir():
        if mod_dir.is_dir():
            for fname in ("domain.py", "application.py", "repositories.py", "events.py"):
                f = mod_dir / fname
                if f.exists():
                    pure_files.append(f)

    assert len(pure_files) >= 6
    for py_file in pure_files:
        imports = _imported_modules(py_file)
        for imp in imports:
            for forbidden in _FORBIDDEN_IN_PURE_LAYERS:
                assert not (imp == forbidden or imp.startswith(forbidden + ".")), (
                    f"Architecture violation in {py_file.relative_to(APP_DIR)}: forbidden import '{imp}'"
                )


def test_shared_kernel_contains_no_domain_entities():
    allowed_shared = {"__init__.py", "clock.py", "context.py", "errors.py", "events.py", "idempotency.py", "identifiers.py", "pagination.py"}
    actual = {p.name for p in (APP_DIR / "shared").glob("*.py")}
    assert actual <= allowed_shared, f"Unexpected domain files in app/shared/: {actual - allowed_shared}"


def test_no_dependency_cycles_across_enterprise_layers():
    layer_pkgs = ("core", "shared", "infrastructure", "bootstrap")
    graph: dict[str, set[str]] = {pkg: set() for pkg in layer_pkgs}
    for pkg in layer_pkgs:
        for py_file in (APP_DIR / pkg).rglob("*.py"):
            for imp in _imported_modules(py_file):
                for target in layer_pkgs:
                    if target != pkg and (imp == f"app.{target}" or imp.startswith(f"app.{target}.")):
                        graph[pkg].add(target)

    # Check directed graph is acyclic via DFS
    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(node: str) -> None:
        assert node not in visiting, f"Dependency cycle detected involving app.{node}"
        if node in visited:
            return
        visiting.add(node)
        for nxt in graph[node]:
            _dfs(nxt)
        visiting.remove(node)
        visited.add(node)

    for pkg in layer_pkgs:
        _dfs(pkg)


def test_no_hardcoded_oauth_secrets_in_source():
    forbidden_prefix = "GOCSPX" + "-"
    for py_file in APP_DIR.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert forbidden_prefix not in content, f"Hardcoded OAuth secret pattern found in {py_file}"
