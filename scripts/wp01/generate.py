import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "contracts/generated"
GO_IMAGE = "golang:1.27.5-bookworm@sha256:d4287285014a0f2664e06158c254c19ac707abbdc2120e66cf6a5b6b6d29ed8f"


def _go_binary(name):
    found = shutil.which(name)
    if found:
        return found
    local_app_data = os.environ.get("LOCALAPPDATA")
    roots = []
    if local_app_data:
        roots.append(Path(local_app_data) / "Codex/brain/pharmamatch-wp01/go/bin")
    roots.append(ROOT / ".local/go/bin")
    for root in roots:
        candidate = root / (name + ".exe" if os.name == "nt" else name)
        if candidate.exists():
            return str(candidate)
    return None


def write(name, lines):
    file = DEST / name
    file.parent.mkdir(exist_ok=True, parents=True)
    file.write_text("\n".join(lines) + "\n", encoding="utf8", newline="\n")


def typename(s, lang):
    if "$ref" in s:
        return s["$ref"].split("/")[-1]
    if "const" in s:
        return {"ts": json.dumps(s["const"]), "go": "string", "py": "str"}[lang]
    if isinstance(s.get("type"), list):
        base = typename({"type": next(t for t in s["type"] if t != "null")}, lang)
        return {"ts": base + " | null", "go": "*" + base, "py": base + " | None"}[lang]
    if s["type"] == "array":
        child = typename(s["items"], lang)
        return {"ts": f"Array<{child}>", "go": f"[]{child}", "py": f"list[{child}]"}[
            lang
        ]
    return {
        "string": {"ts": "string", "go": "string", "py": "str"},
        "integer": {"ts": "number", "go": "int64", "py": "int"},
        "boolean": {"ts": "boolean", "go": "bool", "py": "bool"},
        "object": {
            "ts": "Record<string, unknown>",
            "go": "map[string]any",
            "py": "dict[str, object]",
        },
    }[s["type"]][lang]


def generate(name):
    spec = json.loads((ROOT / "contracts/openapi" / (name + ".yaml")).read_text())
    ts = [
        "export type Options = {headers?:HeadersInit,query?:URLSearchParams,signal?:AbortSignal}"
    ]
    py = [
        "from __future__ import annotations",
        "import json",
        "from typing import TypedDict, NotRequired",
        "from urllib.request import Request, urlopen",
        "from urllib.parse import quote, urlencode",
    ]
    go = [
        "// Code generated from OpenAPI. DO NOT EDIT.",
        "package " + name,
        'import ("context";"net/http";"net/url";"io";"strings")',
    ]
    methods = [(k, v, a) for k, ops in spec["paths"].items() for v, a in ops.items()]
    if any(
        "requestBody" in operation
        and "application/json" in operation["requestBody"]["content"]
        for _, _, operation in methods
    ):
        go.append('import ("encoding/json";"bytes")')
    for model, schema in spec["components"]["schemas"].items():
        ts.append(f"export type {model} = {{")
        go.append("type " + model + " struct {")
        py.append(f"\nclass {model}(TypedDict):")
        if not schema["properties"]:
            py.append("    pass")
        for field, prop in schema["properties"].items():
            opt = field not in schema.get("required", [])
            ts.append(f"  {field}{'?' if opt else ''}: {typename(prop, 'ts')}")
            go.append(
                f'{field[0].upper() + field[1:]} {typename(prop, "go")} `json:"{field}{",omitempty" if opt else ""}"`'
            )
            typ = typename(prop, "py")
            py.append(f"    {field}: " + (f"NotRequired[{typ}]" if opt else typ))
        ts.append("}")
        go.append("}")
    ts.extend(["export class Client {", "  constructor(private base: string) {}"])
    py.extend(
        [
            "\nclass Client:",
            "    def __init__(self, base: str):",
            "        self.base=base.rstrip('/')",
        ]
    )
    go.append("type Client struct{Base string;HTTP *http.Client}")
    for route, verb, op in methods:
        url = spec["servers"][0]["url"].rstrip("/") + route
        method = verb.upper()
        handler = op["operationId"]
        params = re.findall(r"\{(\w+)\}", route)
        ts_url = re.sub(
            r"\{(\w+)\}", lambda m: "${encodeURIComponent(" + m[1] + ")}", url
        )
        writeop = "requestBody" in op
        json_req = writeop and "application/json" in op["requestBody"]["content"]
        binary_req = writeop and not json_req
        ok_resp = next((v for k, v in op["responses"].items() if k.startswith("2")), {})
        binary_resp = "application/json" not in ok_resp.get("content", {})
        schema = (
            op["requestBody"]["content"]["application/json"]["schema"]["$ref"].split(
                "/"
            )[-1]
            if json_req
            else ""
        )
        args = (
            [p + ":string" for p in params]
            + ([f"body:{schema}"] if json_req else (["body:BodyInit"] if binary_req else []))
            + ["options:Options={}"]
        )
        ts.extend(
            [
                f"  {handler}({', '.join(args)}) {{",
                '    const url=new URL(this.base.replace(/\\/$/,"")+`' + ts_url + "`)",
                "    if(options.query) url.search=options.query.toString()",
                "    const headers=new Headers(options.headers)",
            ]
        )
        if json_req:
            ts.append('    headers.set("Content-Type","application/json")')
        elif binary_req:
            ts.append(
                '    if(!headers.has("Content-Type")) headers.set("Content-Type","application/octet-stream")'
            )
        ts.extend(
            [
                '    return fetch(url,{method:"'
                + method
                + '",headers,signal:options.signal,redirect:"error"'
                + (
                    ",body:JSON.stringify(body)"
                    if json_req
                    else (",body" if binary_req else "")
                )
                + "})",
                "  }",
            ]
        )
        args = (
            ["self"]
            + [p + ": str" for p in params]
            + ([f"body: {schema}"] if json_req else (["body: bytes"] if binary_req else []))
            + [
                "*, headers: dict[str,str] | None=None, query: dict[str,str] | None=None"
            ]
        )
        py_ct = (
            '"application/json"'
            if json_req
            else ('"application/octet-stream"' if binary_req else '"application/json"')
        )
        py.extend(
            [
                f"\n    def {handler}({', '.join(args)}):",
                "        path="
                + repr(url)
                + "".join(
                    '.replace("{' + p + '}",quote(' + p + ',safe=""))' for p in params
                ),
                '        url=self.base+path+("?"+urlencode(query) if query else "")',
                "        data="
                + (
                    "json.dumps(body).encode()"
                    if json_req
                    else ("body" if binary_req else "None")
                ),
                '        request=Request(url,method="'
                + method
                + '",data=data,headers={"Content-Type":'
                + py_ct
                + ",**(headers or {})})",
                "        with urlopen(request,timeout=10) as response:",
                "            return "
                + ("response.read()" if binary_resp else "json.load(response)"),
            ]
        )
        args = (
            ["ctx context.Context"]
            + [p + " string" for p in params]
            + (["body " + schema] if json_req else (["body io.Reader"] if binary_req else []))
            + ["headers http.Header", "query url.Values"]
        )
        go.extend(
            [
                "func(c Client) "
                + handler[0].upper()
                + handler[1:]
                + "("
                + ",".join(args)
                + ")(*http.Response,error){",
                "path:=" + json.dumps(url),
            ]
        )
        for p in params:
            go.append(
                'path=strings.Replace(path,"{' + p + '}",url.PathEscape(' + p + "),1)"
            )
        go.extend(
            ['if len(query)>0{path+="?"+query.Encode()}', "var content io.Reader"]
        )
        if json_req:
            go.append(
                "payload,err:=json.Marshal(body); if err!=nil{return nil,err}; content=bytes.NewReader(payload)"
            )
        elif binary_req:
            go.append("content=body")
        go.extend(
            [
                'req,err:=http.NewRequestWithContext(ctx,"'
                + method
                + '",strings.TrimRight(c.Base,"/")+path,content);if err!=nil{return nil,err}',
                "if headers!=nil{req.Header=headers.Clone()}",
                (
                    'if req.Header.Get("Content-Type")==""{req.Header.Set("Content-Type","application/octet-stream")}'
                    if binary_req
                    else 'req.Header.Set("Content-Type","application/json")'
                ),
                "return c.HTTP.Do(req)",
                "}",
            ]
        )
    ts.append("}")
    write(f"typescript/{name}.ts", ts)
    if name == "core":
        (ROOT / "apps/web/lib/core.generated.ts").write_bytes(
            (DEST / "typescript/core.ts").read_bytes()
        )
    write(f"python/{name}.py", py)
    write(f"go/{name}/client.go", go)


if __name__ == "__main__":
    write("go/go.mod", ["module pharmamatch/clients", "", "go 1.27.5"])
    for service in ("core", "ai", "internal"):
        generate(service)
    gofmt = _go_binary("gofmt")
    if gofmt:
        subprocess.run([gofmt, "-w", str(DEST / "go")], check=True)
    elif shutil.which("docker"):
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--mount",
                f"type=bind,source={ROOT},target=/src",
                "--workdir",
                "/src",
                GO_IMAGE,
                "gofmt",
                "-w",
                "contracts/generated/go",
            ],
            check=True,
        )
    else:
        raise RuntimeError("gofmt is unavailable and Docker is not installed")
    subprocess.run(
        [
            "uv",
            "run",
            "--frozen",
            "--project",
            str(ROOT / "services/ai"),
            "ruff",
            "format",
            str(DEST / "python"),
        ],
        check=True,
    )
