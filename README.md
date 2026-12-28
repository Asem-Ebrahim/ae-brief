# AE Brief

Understand any code project in seconds. AE Brief reads a project folder and tells you how to run it, what is missing and where everything is. One Python file, no packages to install.

## Why

In [Atlassian's 2025 survey](https://www.atlassian.com/blog/developer/developer-experience-report-2025), developers named finding information as their top time-waster. AE Brief puts the answers in one place.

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

AE Brief runs on your machine and makes no network requests. It reads the names in `.env` files and drops the values. The page from `--open` includes file paths and names from your code, so check it before you share it.

## Limits

It matches patterns in the text and does not run the code. Routes that are built while the program runs will not appear.

## Run the tests

```
python -m unittest discover -s tests
```
