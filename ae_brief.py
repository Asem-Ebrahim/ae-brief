#!/usr/bin/env python3
"""AE Brief: understand any code project in seconds.

    python ae_brief.py                    brief of the current folder
    python ae_brief.py path/to/project    brief of another project
    python ae_brief.py . --open           searchable page in your browser
    python ae_brief.py . --find login     where is login handled?

It runs on your machine, sends nothing anywhere and never reads .env values.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import webbrowser
from html import escape
from pathlib import Path

VERSION = "0.1.0"
LOGO = r"""
          ______  ____________
         / /\   \ \____________\
        / /  \   \  _________
       / / /\ \   \ \_________\
      / / /__\ \   \  ____________
     /_/ /____\ \___\ \____________\
"""
SKIP = {"node_modules", "dist", "build", "out", "vendor", "venv", "env", "target", "coverage", "__pycache__", "bower_components", "Pods", "obj", "bin", "site-packages"}
LANGS = {".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".vue": "Vue", ".svelte": "Svelte",
         ".py": "Python", ".go": "Go", ".rs": "Rust", ".php": "PHP", ".rb": "Ruby", ".java": "Java", ".kt": "Kotlin", ".swift": "Swift", ".dart": "Dart", ".cs": "C#", ".c": "C", ".h": "C",
         ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".ex": "Elixir", ".exs": "Elixir", ".erl": "Erlang", ".lua": "Lua", ".sh": "Shell", ".ps1": "PowerShell", ".html": "HTML", ".css": "CSS", ".scss": "CSS", ".sql": "SQL"}
NO_LOGIC = {"HTML", "CSS", "SQL"}
FRAMEWORKS = {"next": "Next.js", "react": "React", "react-native": "React Native", "expo": "Expo", "vue": "Vue", "nuxt": "Nuxt", "svelte": "Svelte", "@angular/core": "Angular", "express": "Express", "fastify": "Fastify",
              "@nestjs/core": "NestJS", "koa": "Koa", "electron": "Electron", "vite": "Vite", "three": "Three.js", "tailwindcss": "Tailwind", "prisma": "Prisma", "mongoose": "MongoDB", "pg": "PostgreSQL", "mysql2": "MySQL",
              "redis": "Redis", "socket.io": "Socket.IO", "stripe": "Stripe", "django": "Django", "flask": "Flask", "fastapi": "FastAPI", "sqlalchemy": "SQLAlchemy", "pandas": "pandas", "torch": "PyTorch",
              "laravel/framework": "Laravel", "rails": "Rails", "github.com/gin-gonic/gin": "Gin", "axum": "Axum", "tokio": "Tokio"}
METHODS = "get|post|put|patch|delete|all"

ENV = [re.compile(p) for p in (
    r"process\.env\.([A-Z][A-Z0-9_]+)", r"process\.env\[\s*['\"]([A-Z][A-Z0-9_]+)['\"]", r"import\.meta\.env\.([A-Z][A-Z0-9_]+)",
    r"os\.environ(?:\.get\(|\[)\s*['\"]([A-Z][A-Z0-9_]+)['\"]", r"os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]", r"os\.Getenv\(\s*\"([A-Z][A-Z0-9_]+)\"",
    r"\benv::var\(\s*\"([A-Z][A-Z0-9_]+)\"", r"\benv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]", r"\bENV(?:\.fetch\(|\[)\s*['\"]([A-Z][A-Z0-9_]+)['\"]")]
# Set by the system or by build tools, so nobody has to fill them in.
SYSTEM_ENV = {"NODE_ENV", "PATH", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMFILES", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "USER", "USERNAME", "SHELL", "PWD", "CI", "DEV", "PROD", "MODE", "SSR", "BASE_URL", "NO_COLOR", "FORCE_COLOR", "TERM"}
PORTS = [re.compile(p) for p in (r"\.listen\(\s*(\d{2,5})\b", r"PORT\b[^\n]{0,24}?(?:\|\||\?\?|,|=)\s*['\"]?(\d{4,5})\b", r"\bport\s*[:=]\s*(\d{4,5})\b")]
ROUTES = [
    (re.compile(r"\b(?:app|router|server|api|route|fastify)\.(" + METHODS + r")\(\s*['\"`](/[^'\"`\s]*)['\"`]"), 1, 2),
    (re.compile(r"@\w+\.(" + METHODS + r")\(\s*['\"](/[^'\"]*)['\"]"), 1, 2),
    (re.compile(r"@\w+\.route\(\s*['\"](/[^'\"]*)['\"]"), None, 1),
    (re.compile(r"\bRoute::(" + METHODS + r")\(\s*['\"](/?[^'\"]*)['\"]"), 1, 2),
    (re.compile(r"\bHandleFunc\(\s*\"(?:[A-Z]+ )?(/[^\"]*)\""), None, 1),
    (re.compile(r"\b(?:path|pathname|url|route|p)\s*={2,3}\s*['\"`](/[^'\"`\s]*)['\"`]"), None, 1),
    (re.compile(r"\b(?:path|pathname|url|route|p)\.startsWith\(\s*['\"`](/[^'\"`\s]+)['\"`]"), None, 1),
]
VERB = re.compile(r"\bmethod\s*={2,3}\s*['\"](GET|POST|PUT|PATCH|DELETE)['\"]")
SYMBOLS = [re.compile(p) for p in (
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\*?\s+([A-Za-z_$][\w$]*)", r"^(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function|\([^)]*\)\s*(?::[^=]+)?=>|\w+\s*=>)",
    r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?(?:public\s+)?(?:final\s+)?(?:class|interface|struct|trait|enum)\s+([A-Za-z_]\w*)", r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)",
    r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)", r"^\s*(?:public|private|protected)\s+(?:static\s+)?function\s+([A-Za-z_]\w*)", r"^\s*defp?\s+([a-z_]\w*)")]
TODO = re.compile(r"(?://|#|/\*|<!--|--)\s*(TODO|FIXME|HACK|BUG|XXX)\b[:\s(-]*(.*)")


def read(path, limit=1_000_000):
    try:
        if path.stat().st_size > limit:
            return ""
        return path.read_text("utf-8", "replace")
    except OSError:
        return ""


def load_json(path):
    try:
        data = json.loads(read(path))
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def walk(root):
    """Every source file, without dependencies, build output, hidden folders or minified code."""
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
        for name in sorted(files):
            path = Path(folder) / name
            if path.suffix.lower() in LANGS and ".min." not in name and not name.endswith(".d.ts"):
                yield path


def env_names(root):
    """Names only. The value after = is dropped as the line is read."""
    found = {}
    for path in sorted(root.glob(".env*")):
        if path.is_file():
            names = {m.group(1) for line in read(path).splitlines() if (m := re.match(r"\s*(?:export\s+)?([A-Za-z_]\w*)\s*=", line))}
            found[path.name] = names
    return found


def git(root, *args):
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
        return r.stdout.rstrip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def history(root):
    # A repository further up the tree says nothing about this project unless it tracks these files.
    top = git(root, "rev-parse", "--show-toplevel")
    if not top or (Path(top).resolve() != root and not git(root, "ls-files", "--", ".")):
        return None
    commits = [dict(zip(("when", "text"), line.split("\t", 1))) for line in git(root, "log", "-5", "--format=%cr%x09%s", "--", ".").splitlines()]
    changed = [line[3:] for line in git(root, "status", "--porcelain", "--", ".").splitlines()]
    return {"branch": git(root, "branch", "--show-current"), "commits": commits, "changed": changed, "env_tracked": [f for f in git(root, "ls-files", "--", ".env", ".env.local", ".env.production").splitlines() if f]}


def about(root, package):
    if package.get("description"):
        return package["description"]
    for name in ("README.md", "readme.md", "Readme.md", "README.rst", "README.txt", "README"):
        code = False
        for line in read(root / name).splitlines():
            if line.startswith("```"):
                code = not code
            text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)|<[^>]+>|[*_`]", lambda m: m.group(1) or "", line).strip()
            if not code and len(text) > 25 and not text.endswith(":") and "http" not in text and not text.startswith(("#", "|", ">", "-", "=", "*")):
                return text[:240]
    return ""


def stack_and_commands(root, package, sources):
    names, stack, commands = set(), [], []

    def add(label, command):
        if command not in [c["command"] for c in commands]:
            commands.append({"label": label, "command": command})

    if package:
        names |= set(package.get("dependencies") or {}) | set(package.get("devDependencies") or {})
        tool = next((t for f, t in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun")) if (root / f).exists()), "npm")
        if names:
            add("Install", f"{tool} install")
        scripts = package.get("scripts") or {}
        for want, label in (("dev", "Run while developing"), ("start", "Run"), ("serve", "Serve"), ("test", "Test"), ("build", "Build"), ("lint", "Lint")):
            if want in scripts and "no test specified" not in str(scripts[want]):
                add(label, f"{tool} run {want}")
        for name in scripts:
            if name not in ("dev", "start", "serve", "test", "build", "lint") and not re.match(r"(pre|post)", name):
                add(name, f"{tool} run {name}")
    requirements = read(root / "requirements.txt")
    pyproject = read(root / "pyproject.toml")
    if requirements:
        names |= {m.group(0).lower() for line in requirements.splitlines() if (m := re.match(r"[A-Za-z][\w.-]*", line))}
        add("Install", "pip install -r requirements.txt")
    elif pyproject:
        add("Install", "pip install -e .")
    names |= {n for n in FRAMEWORKS if re.search(r"[\"'\s]" + re.escape(n) + r"[\"'\s=<>~\[]", pyproject + read(root / "Cargo.toml") + read(root / "Gemfile") + read(root / "go.mod") + read(root / "composer.json"))}
    if (root / "manage.py").exists():
        add("Run", "python manage.py runserver")
    if (root / "go.mod").exists():
        add("Run", "go run ."); add("Test", "go test ./...")
    if (root / "Cargo.toml").exists():
        add("Run", "cargo run"); add("Test", "cargo test")
    if (root / "artisan").exists():
        add("Run", "php artisan serve")
    for f in ("compose.yml", "compose.yaml", "docker-compose.yml", "docker-compose.yaml"):
        if (root / f).exists():
            add("Run with Docker", "docker compose up"); break
    for m in re.finditer(r"^([a-zA-Z][\w-]*):(?!=)", read(root / "Makefile"), re.M):
        add(f"make {m.group(1)}", f"make {m.group(1)}")
    if not any(c["label"].startswith("Run") for c in commands):
        for name, runner in (("server.js", "node"), ("index.js", "node"), ("app.js", "node"), ("main.js", "node"), ("main.py", "python"), ("app.py", "python"), ("server.py", "python")):
            if (root / name).exists():
                add("Run", f"{runner} {name}"); break
    if not any("est" in c["label"] for c in commands):
        tests = [s for s in sources if re.match(r"test_.*\.py$", s.name)]
        if tests:
            pytest = "pytest" in names or "pytest" in pyproject
            folder = tests[0].parent.relative_to(root).as_posix()
            add("Test", "pytest" if pytest else f"python -m unittest discover -s {folder}")
    for name in FRAMEWORKS:
        if name in names and FRAMEWORKS[name] not in stack:
            stack.append(FRAMEWORKS[name])
    if (root / "Dockerfile").exists():
        stack.append("Docker")
    order = ["Install", "Run while developing", "Run", "Serve", "Run with Docker", "Test", "Build", "Lint"]
    commands.sort(key=lambda c: order.index(c["label"]) if c["label"] in order else 99)
    return stack, commands


def next_route(rel):
    m = re.search(r"(?:^|/)app/(.*?)/?route\.[jt]s$", rel) or re.search(r"(?:^|/)pages/(api/.*)\.[jt]s$", rel)
    return "/" + re.sub(r"\([^)]*\)/|/index$", "", m.group(1)) if m else None


def analyse(target):
    root = Path(target).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"  There is no folder at {root}")
    package, sources = load_json(root / "package.json"), list(walk(root))
    languages, files, env, ports, routes, symbols, todos = {}, [], {}, {}, [], [], []
    for path in sources:
        text, rel, lang = read(path), path.relative_to(root).as_posix(), LANGS[path.suffix.lower()]
        lines = text.splitlines()
        if not lines or max(map(len, lines[:20])) > 5000:
            continue
        languages[lang] = languages.get(lang, 0) + len(lines)
        files.append({"file": rel, "lines": len(lines)})
        testing = bool(re.search(r"(^|/)(tests?|__tests__|spec)/|(\.|_)(test|spec)\.|(^|/)test_", rel))
        if (r := next_route(rel)):
            routes.append({"method": "", "path": r, "file": rel, "line": 1})
        for n, line in enumerate(lines, 1):
            if len(line) > 2000:
                continue
            if (m := TODO.search(line)):
                todos.append({"kind": m.group(1), "text": m.group(2).rstrip("*/-> ").strip()[:160] or "No description", "file": rel, "line": n})
            if lang in NO_LOGIC:
                continue
            for p in SYMBOLS:
                if (m := p.match(line)):
                    symbols.append({"name": m.group(1), "file": rel, "line": n}); break
            if testing:
                continue
            for p in ENV:
                for m in p.finditer(line):
                    if m.group(1) not in SYSTEM_ENV:
                        env.setdefault(m.group(1), {"name": m.group(1), "file": rel, "line": n, "fallback": bool(re.search(re.escape(m.group(1)) + r"['\"]?\]?\)?\s*(\|\||\?\?|,)", line))})
            for p in PORTS:
                for m in p.finditer(line):
                    if 80 <= int(m.group(1)) <= 65535:
                        ports.setdefault(int(m.group(1)), {"port": int(m.group(1)), "file": rel, "line": n})
            for p, method, where in ROUTES:
                for m in p.finditer(line):
                    verb = m.group(method).upper() if method else (v.group(1) if (v := VERB.search(line)) else "")
                    if m.group(where) != "/" or method:
                        routes.append({"method": verb, "path": m.group(where), "file": rel, "line": n})
    seen, unique = set(), []
    for r in routes:
        if (r["method"], r["path"], r["file"]) not in seen:
            seen.add((r["method"], r["path"], r["file"])); unique.append(r)
    env_files = env_names(root)
    filled = set().union(*(names for f, names in env_files.items() if not re.search(r"example|sample|template", f)))
    for e in env.values():
        e["set"] = e["name"] in filled or e["name"] in os.environ
    stack, commands = stack_and_commands(root, package, sources)
    log = history(root)
    notes = []
    missing = [e["name"] for e in env.values() if not e["set"] and not e["fallback"]]
    if missing:
        notes.append(f"{len(missing)} environment {'variable is' if len(missing) == 1 else 'variables are'} not set: {', '.join(missing[:6])}{' and more' if len(missing) > 6 else ''}")
    if (package.get("dependencies") or package.get("devDependencies")) and not (root / "node_modules").exists():
        notes.append("Dependencies are not installed yet")
    if log and log["env_tracked"]:
        notes.append(f"{log['env_tracked'][0]} is tracked by Git, so its secrets are in the history")
    if not any("est" in c["label"] for c in commands):
        notes.append("No test command was found")
    if not list(root.glob("[Rr][Ee][Aa][Dd][Mm][Ee]*")):
        notes.append("There is no README")
    return {"name": package.get("name") or root.name, "root": root.as_posix(), "about": about(root, package), "languages": dict(sorted(languages.items(), key=lambda x: -x[1])), "stack": stack, "commands": commands,
            "env": sorted(env.values(), key=lambda e: (e["set"], e["fallback"], e["name"])), "ports": sorted(ports.values(), key=lambda p: p["port"]), "routes": unique, "symbols": symbols, "todos": todos,
            "files": sorted(files, key=lambda f: -f["lines"]), "git": log, "notes": notes}


def words(text):
    return re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).lower().replace("_", " ").replace("-", " ")


def find(data, query, limit=15):
    """Routes and definitions rank above plain mentions in the code."""
    terms = words(query).split()
    hits = {}

    def offer(score, kind, text, file, line):
        key = (file, line)
        if key not in hits or hits[key]["score"] < score:
            hits[key] = {"score": score, "kind": kind, "text": text, "file": file, "line": line}

    def match(text, base):
        low = words(text)
        if not all(t in low for t in terms):
            return 0
        return base + (30 if low.strip(" /") == " ".join(terms) else 0) + (10 if all(re.search(r"\b" + re.escape(t) + r"\b", low) for t in terms) else 0) - min(len(low), 60) / 10

    for r in data["routes"]:
        if (s := match(r["path"], 100)):
            offer(s, "route", f"{r['method']} {r['path']}".strip(), r["file"], r["line"])
    for d in data["symbols"]:
        if (s := match(d["name"], 90)):
            offer(s, "code", d["name"], d["file"], d["line"])
    for f in data["files"]:
        if (s := match(Path(f["file"]).name, 60)):
            offer(s, "file", Path(f["file"]).name, f["file"], 1)
    if len(hits) < limit:
        for f in data["files"]:
            left = 3
            for n, line in enumerate(read(Path(data["root"]) / f["file"]).splitlines(), 1):
                if left and len(line) < 400 and (s := match(line, 20)):
                    offer(s, "text", line.strip()[:110], f["file"], n); left -= 1
    return sorted(hits.values(), key=lambda h: -h["score"])[:limit]


def paint(on):
    codes = {"blue": "94", "dim": "90", "bold": "1", "warn": "93", "good": "92"}
    return lambda style, text: f"\033[{codes[style]}m{text}\033[0m" if on else str(text)


def show(d, c):
    def title(text, count=None):
        print("\n  " + c("bold", text) + (c("dim", f"  {count}") if count is not None else ""))

    def more(items, n):
        if len(items) > n:
            print(c("dim", f"    and {len(items) - n} more, use --open to see all"))

    total = sum(d["languages"].values()) or 1
    print(c("blue", LOGO))
    print("  " + c("bold", d["name"]))
    if d["about"]:
        print("  " + d["about"])
    parts = [f"{k} {round(v / total * 100)}%" for k, v in list(d["languages"].items())[:4] if v / total >= 0.01]
    print(c("dim", f"  {len(d['files'])} files, {total if d['files'] else 0:,} lines{'. ' + ', '.join(parts) if parts else ''}"))
    if d["stack"]:
        print(c("dim", "  Uses " + ", ".join(d["stack"])))
    if d["commands"]:
        title("How to run it")
        for x in d["commands"][:9]:
            print(f"    {x['label']:<22}{c('blue', x['command'])}")
        more(d["commands"], 9)
    if d["ports"]:
        print(c("dim", "    Ports: " + ", ".join(str(p["port"]) for p in d["ports"][:6])))
    if d["notes"]:
        title("Before you start")
        for n in d["notes"]:
            print("    " + c("warn", "! ") + n)
    if d["git"]:
        title("Where you left off")
        g = d["git"]
        print(f"    Branch {g['branch'] or 'detached'}, {len(g['changed'])} files not committed")
        for f in g["changed"][:4]:
            print(c("dim", f"      {f}"))
        for x in g["commits"][:3]:
            print(f"    {x['when']:<18}{x['text']}")
    if d["env"]:
        title("Environment variables", len(d["env"]))
        for e in d["env"][:10]:
            state = c("good", "set") if e["set"] else c("dim", "has a default") if e["fallback"] else c("warn", "missing")
            print(f"    {e['name']:<30}{state}")
        more(d["env"], 10)
    if d["routes"]:
        title("Routes", len(d["routes"]))
        for r in d["routes"][:12]:
            print(f"    {r['method']:<7}{r['path']:<36}{c('dim', r['file'] + ':' + str(r['line']))}")
        more(d["routes"], 12)
    if d["todos"]:
        title("Unfinished work", len(d["todos"]))
        for t in d["todos"][:6]:
            print(f"    {t['kind']:<7}{t['text'][:60]:<62}{c('dim', t['file'] + ':' + str(t['line']))}")
        more(d["todos"], 6)
    if d["files"]:
        title("Biggest files")
        for f in d["files"][:5]:
            print(f"    {f['lines']:>7,}  {f['file']}")
    print()


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__TITLE__</title><style>
:root{color-scheme:dark;--ink:#eef2fb;--soft:#a9b4cd;--line:#1f2942;--panel:#0d1322;--blue:#8fadff}*{box-sizing:border-box}body{margin:0;background:#05070d;color:var(--ink);font:16px/1.55 "Segoe UI",system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:36px 24px 80px}svg{width:84px;display:block;margin-bottom:26px}h1{font-size:38px;line-height:1.15;margin:0 0 6px;overflow-wrap:anywhere}h2{font-size:20px;margin:0 0 12px}h2 small{color:var(--soft);font-weight:400;margin-left:6px}p{margin:0;max-width:70ch}.soft{color:var(--soft)}
#q{width:100%;margin:26px 0 8px;padding:15px 18px;font:18px inherit;font-family:inherit;color:var(--ink);background:var(--panel);border:1px solid #33446f;outline:0}#q:focus{border-color:var(--blue);box-shadow:0 0 0 3px #4f7cff40}#q::placeholder{color:#8d99b5}
section{margin-top:38px}.two{display:grid;grid-template-columns:1fr 1fr;gap:0 48px}.row{display:flex;gap:14px;align-items:baseline;padding:8px 0;border-bottom:1px solid var(--line);min-width:0}.row>:first-child{flex:1;min-width:0;overflow-wrap:anywhere}
code,.mono{font-family:Consolas,ui-monospace,monospace;font-size:15px}a{color:var(--blue);text-decoration:none;font-family:Consolas,ui-monospace,monospace;font-size:14px;overflow-wrap:anywhere;text-align:right;max-width:55%}a:hover{text-decoration:underline}
button{font:14px inherit;font-family:inherit;color:var(--ink);background:#1b294d;border:0;padding:6px 14px;cursor:pointer}button:hover{background:#2747b8}:focus-visible{outline:2px solid var(--blue);outline-offset:2px}.warn{color:#ffcc7a}.good{color:#7fe0ab}.kind{display:inline-block;min-width:56px;color:var(--soft);font-size:14px}.all{margin-top:12px}
[hidden]{display:none!important}@media(max-width:760px){.two{grid-template-columns:1fr}main{padding:24px 16px 60px}h1{font-size:30px}.row{flex-wrap:wrap;gap:2px 14px}.row a{max-width:100%;text-align:left}}</style></head><body><main>
<svg viewBox="0 0 470 208" role="img" aria-label="AE"><path fill="#fff" d="M112 13.9L144 69.3 63.9 208 0 208zM120 0H184L304.1 208H240.1zM200 0H350L381.2 54H231.2zM244.5 77H356.5L387.6 131H275.6zM288.9 154H438.9L470 208H320.1z"/><path fill="#4f7cff" d="M122.6 134H181.4L202.2 170H101.9z"/></svg>
<h1 id="name"></h1><p id="about"></p><p id="facts" class="soft"></p>
<input id="q" type="search" placeholder="Find a route, function, file or variable" aria-label="Find in this project" autocomplete="off"><div id="results" aria-live="polite" hidden></div><div id="brief"></div>
</main><script id="data" type="application/json">__DATA__</script><script>
const d=JSON.parse(document.getElementById('data').textContent),$=i=>document.getElementById(i);
const el=(t,text,c)=>{const e=document.createElement(t);if(text!=null)e.textContent=text;if(c)e.className=c;return e};
const link=(f,l)=>{const a=el('a',l>1?f+':'+l:f);a.href='vscode://file/'+encodeURI(d.root+'/'+f).replace(/#/g,'%23')+':'+(l||1);a.title='Open in VS Code';return a};
const row=(...x)=>{const r=el('div',null,'row');r.append(...x.filter(Boolean));return r};
const tag=(k,t,m)=>{const s=el('span');if(k!=null)s.append(el('span',k,'kind'));s.append(el('span',t,m?'mono':''));return s};
function section(to,name,items,make,count,first=12){if(!items.length)return;const s=el('section'),h=el('h2',name);if(count)h.append(el('small',items.length));s.append(h,...items.slice(0,first).map(make));
 if(items.length>first){const b=el('button','Show all '+items.length,'all');b.onclick=()=>{b.remove();s.append(...items.slice(first).map(make))};s.append(b)}to.append(s)}
$('name').textContent=d.name;$('about').textContent=d.about;const total=Object.values(d.languages).reduce((a,b)=>a+b,0);
$('facts').textContent=d.files.length+' files, '+total.toLocaleString('en')+' lines. '+Object.entries(d.languages).filter(x=>x[1]/total>=.01).slice(0,4).map(x=>x[0]+' '+Math.round(x[1]/total*100)+'%').join(', ')+(d.stack.length?'. Uses '+d.stack.join(', '):'');
const b=$('brief'),two=el('div',null,'two'),L=el('div'),R=el('div');two.append(L,R);b.append(two);
section(L,'How to run it',d.commands,c=>{const k=el('button','Copy');k.onclick=async()=>{try{await navigator.clipboard.writeText(c.command);k.textContent='Copied'}catch{k.textContent='Select it'}setTimeout(()=>k.textContent='Copy',1400)};const s=el('span');s.append(el('div',c.label,'soft'),el('code',c.command));return row(s,k)});
section(R,'Before you start',d.notes,n=>row(el('span',n,'warn')));
if(d.git)section(R,'Where you left off',[{when:'Branch '+(d.git.branch||'detached'),text:d.git.changed.length+' files not committed'},...d.git.commits],c=>row(el('span',c.text),el('span',c.when,'soft')));
section(R,'Ports',d.ports,p=>row(el('code',p.port),link(p.file,p.line)));
section(b,'Environment variables',d.env,e=>row(el('code',e.name),el('span',e.set?'Set':e.fallback?'Has a default':'Missing',e.set?'good':e.fallback?'soft':'warn'),link(e.file,e.line)),1);
section(b,'Routes',d.routes,r=>row(tag(r.method,r.path,1),link(r.file,r.line)),1);
section(b,'Unfinished work',d.todos,t=>row(tag(t.kind,t.text),link(t.file,t.line)),1,8);
section(b,'Biggest files',d.files,f=>row(link(f.file,1),el('span',f.lines.toLocaleString('en')+' lines','soft')),1,8);
const words=s=>s.replace(/([a-z0-9])([A-Z])/g,'$1 $2').toLowerCase().replace(/[_-]/g,' ');
const all=[...d.routes.map(r=>({k:'Route',t:(r.method+' '+r.path).trim(),s:3,...r})),...d.symbols.map(s=>({k:'Code',t:s.name,s:2,...s})),...d.env.map(e=>({k:'Env',t:e.name,s:2,...e})),...d.files.map(f=>({k:'File',t:f.file,s:1,file:f.file,line:1})),...d.todos.map(t=>({k:t.kind,t:t.text,s:0,...t}))].map(x=>({...x,w:words(x.t)}));
$('q').oninput=()=>{const q=words($('q').value).split(' ').filter(Boolean),box=$('results');box.hidden=!q.length;b.hidden=!!q.length;if(!q.length)return;
 const hit=all.filter(x=>q.every(t=>x.w.includes(t))).sort((a,c)=>(c.w.split(/[^a-z0-9]+/).includes(q[0])-a.w.split(/[^a-z0-9]+/).includes(q[0]))||c.s-a.s||a.w.length-c.w.length);
 box.replaceChildren(el('p',hit.length?hit.length+(hit.length===1?' result':' results'):'Nothing has that name. To search inside the code, run ae_brief.py with --find.','soft'),...hit.slice(0,60).map(x=>row(tag(x.k,x.t,1),link(x.file,x.line))))};
document.onkeydown=e=>{if(e.key==='/'&&document.activeElement!==$('q')){e.preventDefault();$('q').focus()}if(e.key==='Escape'){$('q').value='';$('q').oninput()}};
</script></body></html>"""

def page(d):
    data = json.dumps(d, ensure_ascii=False).replace("<", "\\u003c")
    html = PAGE.replace("__TITLE__", escape(f"{d['name']}, AE Brief"))
    return html.replace("__DATA__", data)


def main(argv=None):
    p = argparse.ArgumentParser(prog="ae_brief", description="Understand any code project in seconds. Nothing leaves your machine.")
    p.add_argument("path", nargs="?", default=".", help="project folder (default: this one)")
    p.add_argument("--find", metavar="WORDS", help="find where something is handled")
    p.add_argument("--open", action="store_true", help="open a searchable page in the browser")
    p.add_argument("--html", metavar="FILE", help="save the page to a file")
    p.add_argument("--json", action="store_true", help="print everything as JSON")
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--version", action="version", version=f"AE Brief {VERSION}")
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    color = sys.stdout.isatty() and not a.no_color and "NO_COLOR" not in os.environ
    if color and os.name == "nt":
        os.system("")
    c, d = paint(color), analyse(a.path)
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=2)); return 0
    if a.find:
        hits = find(d, a.find)
        print()
        for h in hits:
            print(f"  {c('dim', h['kind']):<{15 if color else 7}}{h['text']}\n         {c('blue', h['file'] + ':' + str(h['line']))}")
        print("" if hits else f"  Nothing in {d['name']} matches \"{a.find}\".\n")
        return 0 if hits else 1
    if a.open or a.html:
        out = Path(a.html) if a.html else Path(tempfile.gettempdir()) / f"ae-brief-{re.sub(r'[^A-Za-z0-9]+', '-', d['name']).strip('-') or 'project'}.html"
        out.write_text(page(d), "utf-8")
        print(f"  Saved {out.resolve()}")
        if a.open:
            webbrowser.open(out.resolve().as_uri())
        return 0
    show(d, c)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
