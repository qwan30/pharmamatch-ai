import ast
import sys
from pathlib import Path


def inspect(path):
    tree = ast.parse(path.read_text(encoding="utf8"), filename=str(path))
    names = {}

    def resolve(node):
        if isinstance(node, ast.Name):
            return names.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            return resolve(node.value) + "." + node.attr
        return ""

    def setting(call, key, value):
        return any(
            k.arg == key
            and isinstance(k.value, ast.Constant)
            and k.value.value == value
            for k in call.keywords
        )

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for part in node.names:
                module = (
                    (node.module or "") + "."
                    if isinstance(node, ast.ImportFrom)
                    else ""
                ) + part.name
                if module.split(".")[0] in {
                    "psycopg",
                    "psycopg2",
                    "asyncpg",
                    "sqlalchemy",
                    "pg8000",
                }:
                    yield node, "business-db"
                if isinstance(node, ast.ImportFrom) or part.asname:
                    names[part.asname or part.name] = module
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = resolve(node.func)
            if name in {
                "eval",
                "exec",
                "builtins.eval",
                "builtins.exec",
                "pickle.loads",
                "pickle.load",
                "os.system",
            }:
                yield node, "unsafe-execution"
            if (
                name.startswith("subprocess.")
                and any(k.arg == "shell" for k in node.keywords)
                and not setting(node, "shell", False)
            ):
                yield node, "unsafe-shell"
            if name == "openpyxl.load_workbook" and not all(
                setting(node, k, True) for k in ("read_only", "data_only")
            ):
                yield node, "unsafe-workbook"
        if (
            isinstance(node, ast.ClassDef)
            and any(resolve(base) == "pydantic.BaseModel" for base in node.bases)
            and not any(
                isinstance(stmt, ast.Assign)
                and any(resolve(t) == "model_config" for t in stmt.targets)
                and isinstance(stmt.value, ast.Call)
                and resolve(stmt.value.func) == "pydantic.ConfigDict"
                and setting(stmt.value, "extra", "forbid")
                for stmt in node.body
            )
        ):
            yield node, "extra-fields"


if __name__ == "__main__":
    failed = False
    for folder in sys.argv[1:]:
        for path in Path(folder).rglob("*.py"):
            if ".venv" in path.parts:
                continue
            for node, reason in inspect(path):
                print(f"{path}:{node.lineno} {reason}")
                failed = True
    sys.exit(int(failed))
