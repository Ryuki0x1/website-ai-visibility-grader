# Hosting

## Fictional-only static demo

The fictional-only demo is deployed at https://site-lens-portfolio-demo.pages.dev/ using Cloudflare Pages direct upload. The production deployment uses no Functions. Run `python build_demo.py` to regenerate `public-demo/`: it includes a fictional fixture and removes the URL form; it does not expose `/api/audit` or perform live scans. Serve the folder locally first to verify it. The build refuses unexpected output files so they are not accidentally uploaded.

Cloudflare Pages is one free option: [static asset requests are free](https://developers.cloudflare.com/pages/functions/pricing/) and [Free plan limits apply](https://developers.cloudflare.com/pages/platform/limits/). Confirm the actual account and current limits before deploying. [Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) cannot later be switched to Git integration within the same project; choose the deployment method deliberately. A future public live scanner requires separate safety work below.

The current Python server is for local development only. A public live URL checker requires a separate deployment implementation and abuse protection.

Cloudflare documents that Workers' outbound HTTP is routed through a proxy that restricts access to public Internet services or the Worker's zone origin ([security model](https://developers.cloudflare.com/workers/reference/security-model/)). The standard Workers fetch API does not provide the same arbitrary DNS-to-IP pinning used by the local Python prototype; do not present the two protections as identical. Cloudflare documents restrictions on fetching IP-address URLs in its [known issues](https://developers.cloudflare.com/workers/platform/known-issues/). The `global_fetch_strictly_public` compatibility flag changes same-zone routing, and should be tested for this deployment ([compatibility flags](https://developers.cloudflare.com/workers/configuration/compatibility-flags/)).

If implementing a Workers version, explicitly refuse or manually handle redirects, revalidate every target, bound request count, time and bytes, and add abuse controls before exposing an arbitrary-URL checker. Public-facing protection cannot be inferred from the local tests. Workers Free has published usage limits, but actual account plan, quotas and suitability must be checked at deployment ([Workers limits](https://developers.cloudflare.com/workers/platform/limits/)). There is no requirement to use a paid API or a new domain.
