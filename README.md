<div align="center">

![Site Lens](https://capsule-render.vercel.app/api?type=waving&color=0:086D7C,100:6C43A0&height=190&section=header&text=Site%20Lens&fontSize=48&fontColor=ffffff&fontAlignY=38&animation=fadeIn)

**A closer look at the signals a website exposes.**

[![Tests](https://github.com/Ryuki0x1/website-ai-visibility-grader/actions/workflows/tests.yml/badge.svg)](https://github.com/Ryuki0x1/website-ai-visibility-grader/actions) ![Python](https://img.shields.io/badge/Python-3.11%2B-333333?style=flat-square&logo=python&logoColor=white) ![Demo](https://img.shields.io/badge/Demo-fictional-333333?style=flat-square)

[Live demo](https://site-lens-portfolio-demo.pages.dev/) · [Run locally](#run-the-local-demo) · [How it works](#how-it-works) · [AI agent prompt](#use-with-your-ai-agent)

</div>

# Site Lens — website and AI visibility grader

Site Lens checks a page’s metadata, indexing directives, structured data syntax, and crawler rules. Each finding shows the evidence and what to review next.

**[Explore the public fictional demo](https://site-lens-portfolio-demo.pages.dev/)** · Live URL checks are available only when running locally.

## Inside a report

The fictional report pairs page findings with the site's crawler rules. Each item includes the observed signal and a next step.

![Fictional Site Lens report with page signals and crawler rules](https://raw.githubusercontent.com/Ryuki0x1/readme-screenshots/main/site-lens-report.png)

Crawler access is presented per user agent, with its matching rule visible.

![Fictional crawler rules by user agent](https://raw.githubusercontent.com/Ryuki0x1/readme-screenshots/main/site-lens-crawlers.png)

## Run the local demo

Requires Python 3.11 or newer; no packages or API keys are needed.

```sh
python server.py
```

Open `http://127.0.0.1:8765`. Select **Explore a fictional report** to explore a report without any external request. The URL form checks one public HTTP(S) page and its `robots.txt`; submitted URLs are not saved by this app. Press Ctrl+C in the terminal to stop the server.

On Windows, if Python is not on your PATH, run `powershell -ExecutionPolicy Bypass -File .\run-local.ps1` from this folder. The launcher uses Python on PATH or, if available, the Codex desktop bundled Python. Add `-Test` to run the offline tests. The bundled runtime is owned by Codex and may change with app updates; a separate Python 3.11+ installation also works.

## Verification

- A local browser check of the owner’s public Neelakanta Labs homepage returned HTTP 200, eight page findings, and four crawler signals on 4 December 2026.
- Windows Narrator announced the sample button and report. Keyboard navigation, focus, and a narrow layout were checked.
- `python -m unittest -v` runs the offline suite, including private-address, mixed DNS, redirect, local-origin, and partial-response checks.

## How it works

```mermaid
flowchart LR
  A[Public URL] --> B[Validate and resolve once]
  B --> C[Fetch robots policy using pinned public IP]
  C -->|Checker allowed| D[Fetch page using the same IP]
  D --> E[Deterministic HTML analysis]
  E --> F[Evidence and recommendations]
  C -->|Blocked or unsupported| G[Explain why the check stopped]
```

The app rejects credentials in URLs and private, reserved, mixed public/private, and transition IP addresses. It uses the validated IP for the connection while preserving the original hostname for TLS, doesn't follow redirects, and limits response size and execution time. A 20-second worker deadline includes DNS. The local server accepts submissions only from its own loopback origin and applies a small local rate limit. These controls are adapted in part from this portfolio's MCP toolkit; they are not a substitute for independent security review or network egress controls.

The robots parser supports a conservative subset of plain prefix rules, including matching groups and longest-prefix selection. Unsupported rule syntax, ambiguous user-agent matches, encoded paths, and unavailable or unsafe policies result in an unknown outcome or prevent a live check. A missing robots file permits this checker to attempt the page but crawler-specific outcomes remain unknown. Redirects, non-HTML pages, content compression and nonstandard ports are not supported. The tool checks the submitted page only; it does not crawl the site or verify a crawler actually visited it. JSON-LD is checked for JSON syntax, not schema validity. Contact links are a limited URL-pattern signal, not a conversion audit. No numerical score is assigned.

## Publish the fictional demo

Run `python build_demo.py` and serve `public-demo/` with a static host. This build includes the sample report and no URL input or audit endpoint.

The live checker is a loopback development prototype. A hosted checker would need separate egress and abuse controls and accessibility verification. The report describes observed signals. Actual indexing, crawler visits, and AI recommendations require separate evidence. See [SCOPE.md](SCOPE.md) for supported checks and limitations.

## Use with your AI agent

Clone this repository, open it in your agent, and paste:

```text
Help me set up and use https://github.com/Ryuki0x1/website-ai-visibility-grader for my goal: [describe your goal]. Read the README, scope, and repository instructions first. Check for Python 3.11 or newer, run the offline tests, start the server locally, and show me how to inspect the fictional report. Explain that the public demo is fictional and real URL checks run locally. Ask before checking a website I haven't specified, publishing a service, or changing infrastructure. Keep the server private and explain what was actually verified.
```

![Decorative wave](https://capsule-render.vercel.app/api?type=waving&color=0:086D7C,100:6C43A0&height=90&section=footer)
