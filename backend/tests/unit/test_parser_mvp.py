import os
from pathlib import Path

from app.parser.ast_parser import MVP_LANGUAGES, parse_repository


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_unsupported_language_is_graceful(tmp_path: Path) -> None:
    # detector.py maps .rs to rust; rust is not MVP-supported for parsing
    _write(tmp_path / "main.rs", "fn main() { println!(\"hi\"); }\n")

    parsed = parse_repository(str(tmp_path))
    assert len(parsed) == 1
    assert parsed[0].language == "rust"
    assert any(e.startswith("unsupported_language:") for e in parsed[0].parse_errors)


def test_python_extraction_imports_functions_classes(tmp_path: Path) -> None:
    _write(
        tmp_path / "app.py",
        "\n".join(
            [
                "import os",
                "from pathlib import Path",
                "",
                "class A:",
                "    def m(self):",
                "        return 1",
                "",
                "def f(x):",
                "    return x + 1",
                "",
                "X = 3",
            ]
        )
        + "\n",
    )

    parsed = parse_repository(str(tmp_path))
    assert len(parsed) == 1
    pf = parsed[0]
    assert pf.language in MVP_LANGUAGES
    assert pf.file_path == "app.py"
    assert pf.parse_errors == []
    assert len(pf.imports) >= 1
    assert any(fn.name == "f" for fn in pf.functions)
    assert any(fn.qualified_name == "A.m" for fn in pf.functions)
    assert any(c.name == "A" for c in pf.classes)
    assert any(v.name == "X" for v in pf.top_level_vars)


def test_typescript_extraction_imports_and_function(tmp_path: Path) -> None:
    _write(
        tmp_path / "mod.ts",
        "\n".join(
            [
                "import { x } from './x';",
                "",
                "export function add(a: number, b: number) {",
                "  return a + b;",
                "}",
            ]
        )
        + "\n",
    )

    parsed = parse_repository(str(tmp_path))
    assert len(parsed) == 1
    pf = parsed[0]
    assert pf.language == "typescript"
    assert pf.parse_errors == []
    assert len(pf.imports) >= 1
    assert any(fn.name == "add" for fn in pf.functions)

