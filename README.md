# AE Brief

For when you open a project and have no idea where to start. Point AE Brief at the folder and it tells you how to run it, what's missing and where everything is. It's one Python file and you don't install any packages.

## Why

Developers in [Atlassian's 2025 survey](https://www.atlassian.com/blog/developer/developer-experience-report-2025) said finding information wastes more of their time than anything else. I wanted those answers in one place.

## Use it

You need Python 3.8 or newer.

```
python ae_brief.py path/to/project
python ae_brief.py path/to/project --open
python ae_brief.py path/to/project --find login
```

- **No option:** a summary in the terminal
- **`--open`:** a searchable page in your browser, with links that open the exact line in VS Code
- **`--find`:** where something is handled, with routes and functions listed first

`--html FILE` saves the page and `--json` prints the data for other tools.

## What it tells you

- How to install, run, test and build the project
- Which environment variables the code needs and which are missing
- Every route, with its file and line
- Your branch, uncommitted files and last commits
- TODO and FIXME comments
- Ports, frameworks, languages and the biggest files

## Languages

It finds functions and classes in JavaScript, TypeScript, Python, Go, Rust, PHP, Java, Ruby, C# and Elixir. It finds routes in Express, Fastify, Flask, FastAPI, Laravel, Next.js, Go and plain Node.js servers.

## Privacy

It runs on your machine and makes no network requests. From `.env` files it keeps the names and drops the values. The page from `--open` has file paths and names from your code in it, so have a look before you share it.

## Limits

It looks for patterns in the text and never runs the code. If your routes get built while the program runs, it won't see them.

## Run the tests

```
python -m unittest discover -s tests
```
