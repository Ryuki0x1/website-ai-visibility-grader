# Website and AI visibility grader — initial scope

## Audience and outcome

Help a founder or marketer identify observable technical and on-page issues on a public business website. A user supplies a public URL and receives a transparent, prioritized report with the evidence behind each finding. A portfolio reviewer should be able to run a fictional/local demo and see precisely what was checked.

## Proposed checks

Inspect the fetched page's response and final URL, title, meta description, H1 headings, canonical link, viewport declaration, and parseable structured-data presence. Where safely obtainable, inspect `robots.txt` and report explicit crawler rules with their matching user agent and URL scope. Check whether the page exposes observable contact or action links; do not claim to measure conversion rate.

Each finding should include observed evidence, a severity and a clear limitation. A score, if included, must show its criteria, weights, missing-data handling and version; it is a heuristic, not a measurement of search ranking, AI citations, accessibility compliance or business performance. Do not claim a site is indexed, that a crawler has actually visited it, or that an AI model will cite it. An inaccessible page, timeout, disallowed crawl or unavailable `robots.txt` must be reported as unknown or blocked rather than silently scored as a failure or success.

Separate crawler controls by their documented purposes. OpenAI distinguishes its search crawler from its training crawler, while Google's `Google-Extended` controls specified Gemini uses rather than Search inclusion. Report observed rules as signals, not evidence of indexing, training, crawling, or answers. See [OpenAI's crawler documentation](https://developers.openai.com/api/docs/bots), [Google-Extended documentation](https://developers.google.com/crawling/docs/google-extended), and [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html): robots.txt is not an access-control mechanism.

## Initial safety and privacy boundaries

Accept only public HTTP(S) targets. Design and test defenses against private and reserved IP addresses, DNS rebinding, unsafe redirects and resource exhaustion before making arbitrary network fetching available. Respect site access instructions and applicable robots rules; avoid forms, login, credential-bearing URLs and actions that change data. Apply input limits, timeouts and a bounded download size. Treat page content as untrusted; never allow it to issue instructions or supply trusted scores.

Start without lead capture or storage of submitted URLs. If contact collection is added later, explain purpose, retention and consent, and obtain appropriate confirmation before integrating any real notification or CRM. Use fictional fixtures and isolated systems for testing.

## Cost and architecture

Begin with deterministic checks and local fixtures; no model API, domain purchase or paid service is required. Evaluate reuse of the existing `mcp-gtm-toolkit` audit without assuming its fetch policy or deployment environment is sufficient. Verify current free hosting limits and actual account eligibility before deployment. Do not change the live Neelakanta website or infrastructure without inspecting it and the relevant boundaries first.

## Acceptance

Provide a reproducible setup, visible methodology, safety and accessibility tests, clear error/unknown states, a complete end-to-end fictional or controlled-site demonstration, and honest deployment/usage limitations. Publish a repository and, if feasible on the verified free path, a live demo. Record the walkthrough after the portfolio projects are built.
