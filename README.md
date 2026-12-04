# Site Lens — website and AI visibility grader

Site Lens checks observable website signals and explains what needs review. It inspects page metadata, headings, canonical and viewport declarations, JSON-LD syntax, contact-link patterns, indexing directives, and selected crawler rules. Findings include evidence and practical next steps. It does not claim a page is indexed, visited by a crawler, recommended by an AI model, or accessible by a particular standard.

**[Explore the public fictional demo](https://site-lens-portfolio-demo.pages.dev/)** · Live URL checks are available only when running locally.

## Use with your AI agent

Clone this repository, open it in your agent, and paste:

```text
Help me set up and use https://github.com/Ryuki0x1/website-ai-visibility-grader for my goal: [describe your goal]. Read the README, scope, and repository instructions first. Check for Python 3.11 or newer, run the offline tests, start the server locally, and show me how to inspect the fictional report. Explain that the public demo is fictional and real URL checks run locally. Ask before checking a website I haven't specified, publishing a service, or changing infrastructure. Keep the server private and explain what was actually verified.
```

## Run the local demo

Requires Python 3.11 or newer; no packages or API keys are needed.

```sh
python server.py
```

Open `http://127.0.0.1:8765`. Select **Explore a fictional report** to explore a report without any external request. The URL form checks one public HTTP(S) page and its `robots.txt`; submitted URLs are not saved by this app. Press Ctrl+C in the terminal to stop the server.

On Windows, if Python is not on your PATH, run `powershell -ExecutionPolicy Bypass -File .\run-local.ps1` from this folder. The launcher uses Python on PATH or, if available, the Codex desktop bundled Python. Add `-Test` to run the offline tests. The bundled runtime is owned by Codex and may change with app updates; a separate Python 3.11+ installation also works.

Run the offline tests with `python -m unittest -v`. On 4 December 2026, a read-only check of the owner's public Neelakanta Labs homepage returned HTTP 200 with eight page findings and four crawler signals. That is one observed run, not proof that other sites or every network path will work.

The owner confirmed that Windows Narrator announced the sample button and report. Keyboard navigation, focus and a narrow-screen layout were also checked; this is a targeted accessibility check, not a full accessibility certification. On 4 December 2026 the local browser-to-report flow was tested against the owner's public homepage. Offline safety tests cover private addresses, mixed DNS, rejected redirects, local origin checks and partial responses.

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

## Status and safety

For a static fictional-only demo, run `python build_demo.py` and serve `public-demo/` with any static host. The generated demo has no URL input or server-side audit endpoint; it loads a fictional report. On Windows without Python on PATH, use the Python interpreter found by Codex or install Python 3.11+. Do not use this static package as proof that public URL checks are available.

The live URL checker is a **local development prototype**. Do not expose the Python server to the internet. A hosted checker needs its own threat model, network-level egress protections, abuse controls, accessibility review and verification of hosting limits. The URL-fetcher tests and one controlled-site check do not prove SSRF or robots handling is complete. The [public demo](https://site-lens-portfolio-demo.pages.dev/) shows fictional data only and cannot check submitted URLs. No leads are collected, messages sent or paid APIs used. The walkthrough is deferred until the portfolio projects are built. See [SCOPE.md](SCOPE.md) for the full project intent.
