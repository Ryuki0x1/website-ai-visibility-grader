"""Deterministic website observations and a conservative, pinned fetcher.

The URL validation and pinned connection approach are adapted from this
portfolio's mcp-gtm-toolkit/src/gtm_toolkit/fetch.py.
"""
from __future__ import annotations

import http.client
import ipaddress
import json
import socket
import ssl
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit

USER_AGENT = "NeelakantaLabsBot"
MAX_BYTES = 512_000


class AuditError(ValueError):
    pass


def public_address(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
        if not ip.is_global or ip.is_multicast or ip.is_reserved or '%' in value:
            return False
        if isinstance(ip, ipaddress.IPv6Address):
            blocked = ('::ffff:0:0/96', '64:ff9b::/96', '64:ff9b:1::/48', '2001::/32', '2002::/16')
            return not ip.is_site_local and not any(ip in ipaddress.ip_network(n) for n in blocked)
        return True
    except ValueError:
        return False


def validate_target(url: str) -> tuple[str, int, str, list[str]]:
    if not isinstance(url, str) or len(url) > 2048 or any(ord(c) < 33 or c == '\\' for c in url):
        raise AuditError('Enter a valid public HTTP or HTTPS URL.')
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port if parts.port is not None else (443 if parts.scheme.lower() == 'https' else 80)
        if parts.scheme.lower() not in ('http', 'https') or not host or parts.username is not None or parts.password is not None:
            raise ValueError()
        if '%' in host or host.endswith('.') or port not in (80, 443):
            raise ValueError()
        host = host.encode('idna').decode('ascii').lower()
        if any(part in ('.', '..') for part in parts.path.split('/')):
            raise ValueError()
    except (ValueError, UnicodeError) as exc:
        raise AuditError('Enter an HTTP(S) URL without credentials or a nonstandard port.') from exc
    try:
        addresses = sorted({entry[4][0] for entry in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    except OSError as exc:
        raise AuditError('The website hostname could not be resolved.') from exc
    if not addresses or any(not public_address(ip) for ip in addresses):
        raise AuditError('Only websites resolving exclusively to public addresses can be checked.')
    netloc = f'[{host}]' if ':' in host else host
    if port != (443 if parts.scheme.lower() == 'https' else 80):
        netloc += f':{port}'
    clean = urlunsplit((parts.scheme.lower(), netloc, parts.path or '/', parts.query, ''))
    if not clean.isascii():
        raise AuditError('URL paths must use ASCII or percent encoding.')
    return host, port, clean, addresses


class PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, port, address, timeout):
        super().__init__(host, port, timeout=timeout)
        self.address = address

    def connect(self):
        self.sock = socket.create_connection((self.address, self.port), self.timeout)


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, port, address, timeout):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        sock = socket.create_connection((self.address, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    content_type: str
    body: str
    robots_header: str


def fetch(url: str, *, deadline: float, text_types: tuple[str, ...], target=None) -> Response:
    if target is None:
        host, port, clean, addresses = validate_target(url)
    else:
        host, port, original, addresses = target
        requested, validated = urlsplit(url), urlsplit(original)
        if (requested.scheme, requested.netloc) != (validated.scheme, validated.netloc):
            raise AuditError('The request does not match the validated website origin.')
        clean = url
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise AuditError('The website check timed out.')
    parts = urlsplit(clean)
    conn = (PinnedHTTPS if parts.scheme == 'https' else PinnedHTTP)(host, port, addresses[0], min(5, remaining))
    try:
        path = urlunsplit(('', '', parts.path, parts.query, ''))
        conn.request('GET', path, headers={'User-Agent': USER_AGENT, 'Accept': ', '.join(text_types), 'Accept-Encoding': 'identity'})
        response = conn.getresponse()
        if 300 <= response.status < 400:
            raise AuditError('The website redirected. Redirects are not followed in this version; enter the final URL.')
        kind = response.getheader('Content-Type', '').split(';', 1)[0].strip().lower()
        if response.getheader('Content-Encoding', 'identity').strip().lower() not in ('', 'identity'):
            raise AuditError('The website used an unsupported content encoding.')
        if response.status == 404 and parts.path == '/robots.txt':
            return Response(clean, 404, kind, '', '')
        if response.status < 200 or response.status >= 300:
            raise AuditError(f'The website returned HTTP {response.status}.')
        if response.status == 206 or response.getheader('Content-Range'):
            raise AuditError('The website returned a partial response.')
        if kind not in text_types:
            raise AuditError('The website returned an unsupported content type.')
        data = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AuditError('The website check timed out.')
            if conn.sock:
                conn.sock.settimeout(min(5, remaining))
            chunk = response.read1(min(16384, MAX_BYTES + 1 - len(data)))
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise AuditError('The website response is too large to check.')
            if not chunk:
                if response.length is not None and response.length > 0:
                    raise AuditError('The website response was incomplete.')
                break
        return Response(clean, response.status, kind, bytes(data).decode('utf-8', errors='replace'), response.getheader('X-Robots-Tag', '')[:500])
    except (OSError, http.client.HTTPException) as exc:
        raise AuditError('The website request failed or timed out.') from exc
    finally:
        conn.close()


def robots_rule(body: str, target: str, agent: str) -> tuple[str, str]:
    # Support plain prefix rules, merging groups of equal specificity and
    # selecting the longest path. Fail closed on unsupported encodings/patterns.
    body = body.removeprefix('\ufeff')
    if '\ufffd' in body:
        return 'unknown', 'The robots file contains undecodable text.'
    path = urlsplit(target).path or '/'
    if urlsplit(target).query:
        path += '?' + urlsplit(target).query
    if '%' in path:
        return 'unknown', 'Encoded URL paths are not evaluated.'
    groups, agents, rules = [], [], []
    saw_rule = False
    for raw in body.splitlines():
        field, sep, value = raw.split('#', 1)[0].partition(':')
        if not sep:
            continue
        field, value = field.strip().lower(), value.strip()
        if field == 'user-agent':
            if saw_rule:
                groups.append((agents, rules))
                agents, rules, saw_rule = [], [], False
            if value:
                agents.append(value.lower())
        elif field in ('allow', 'disallow') and agents:
            saw_rule = True
            if value:
                rules.append((value, field == 'allow', any(c in value for c in ('*', '$', '%'))))
    if agents:
        groups.append((agents, rules))
    token = agent.lower()
    specific = [(len(a), group_rules) for names, group_rules in groups for a in names if a != '*' and a == token]
    if specific:
        longest = max(length for length, _ in specific)
        selected = [r for length, group in specific if length == longest for r in group]
    else:
        if any(a != '*' and (a in token or token in a) for names, _ in groups for a in names):
            return 'unknown', 'An ambiguous user-agent rule requires manual review.'
        selected = [r for names, group in groups if '*' in names for r in group]
    if any(unsupported for _, _, unsupported in selected):
        return 'unknown', 'This user-agent group has unsupported rule syntax.'
    matches = [(len(prefix.encode('utf-8')), allow, prefix) for prefix, allow, _ in selected if path.startswith(prefix)]
    if not matches:
        return 'allowed', 'No matching restriction found in the selected group.'
    length = max(n for n, _, _ in matches)
    allowed = any(allow for n, allow, _ in matches if n == length)
    prefix = next(prefix for n, allow, prefix in matches if n == length and allow == allowed)
    return ('allowed' if allowed else 'blocked'), f'{"Allow" if allowed else "Disallow"}: {prefix[:180]}'


def robots_decision(body: str, target: str, agent: str) -> str:
    return robots_rule(body, target, agent)[0]


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.in_title = False
        self.h1_count = 0
        self.description = ''
        self.canonical = ''
        self.viewport = ''
        self.robots = ''
        self.links = 0
        self.action_links = 0
        self.json_scripts = []
        self.in_json = False
        self.current_json = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'title': self.in_title = True
        if tag == 'h1': self.h1_count += 1
        if tag == 'a' and attrs.get('href'):
            self.links += 1
            href = attrs['href'].lower()
            if not href.startswith(('javascript:', 'data:')) and any(word in href for word in ('contact', 'booking', 'book-', 'quote', 'enquir', 'inquir')):
                self.action_links += 1
        if tag == 'meta':
            name = (attrs.get('name') or '').lower()
            if name == 'description': self.description = attrs.get('content') or ''
            if name == 'viewport': self.viewport = attrs.get('content') or ''
            if name in ('robots', 'googlebot'): self.robots += ' ' + (attrs.get('content') or '')
        if tag == 'link' and 'canonical' in (attrs.get('rel') or '').lower().split(): self.canonical = attrs.get('href') or ''
        if tag == 'script' and (attrs.get('type') or '').lower().split(';')[0].strip() == 'application/ld+json':
            self.in_json = True
            self.current_json = []

    def handle_endtag(self, tag):
        if tag == 'title': self.in_title = False
        if tag == 'script' and self.in_json:
            self.json_scripts.append(''.join(self.current_json))
            self.in_json = False

    def handle_data(self, data):
        if self.in_title: self.title_parts.append(data)
        if self.in_json: self.current_json.append(data)


def analyze(html: str, url: str, *, robots: str | None, status: int = 200, robots_header: str = '') -> dict:
    parser = PageParser()
    parser.feed(html)
    title = ' '.join(' '.join(parser.title_parts).split())[:300]
    description = ' '.join(parser.description.split())[:500]
    valid_json = 0
    for script in parser.json_scripts:
        try:
            json.loads(script)
            valid_json += 1
        except (ValueError, RecursionError):
            pass
    findings = []
    def add(label, ok, evidence, guidance):
        findings.append({'label': label, 'status': 'observed' if ok else 'review', 'evidence': evidence, 'guidance': guidance})
    add('Page title', bool(title), title or 'No title was found.', 'Give each important page a clear, specific title.')
    add('Meta description', bool(description), description or 'No meta description was found.', 'Write a useful description of the page.')
    add('Main heading', parser.h1_count == 1, f'{parser.h1_count} H1 heading(s) found.', 'Use a clear main heading; page structure matters more than a fixed count.')
    add('Canonical link', bool(parser.canonical), parser.canonical[:500] or 'No canonical link was found.', 'Check that the canonical URL points to the intended page.')
    add('Mobile viewport', bool(parser.viewport), parser.viewport[:300] or 'No viewport declaration was found.', 'Check the page layout on narrow screens.')
    add('Structured data', valid_json > 0, f'{valid_json} of {len(parser.json_scripts)} JSON-LD block(s) parsed as JSON.', 'Valid JSON alone does not establish schema or rich-result eligibility.')
    add('Contact or enquiry link', parser.action_links > 0, f'{parser.action_links} matching link(s) found in page HTML.', 'Check that a visitor can easily contact you; this is a limited URL-pattern check.')
    directives = (parser.robots + ' ' + robots_header).strip()
    directive_tokens = {token.strip().lower() for token in directives.replace(';', ',').replace(' ', ',').split(',') if token.strip()}
    add('Indexing directives', not ({'noindex', 'none'} & directive_tokens), directives[:500] or 'No robots meta or X-Robots-Tag directive found.', 'A page without noindex is not necessarily indexed.')
    findings.sort(key=lambda item: item['status'] != 'review')
    crawler = []
    for agent, purpose in [('OAI-SearchBot', 'ChatGPT search'), ('GPTBot', 'OpenAI model training'), ('Googlebot', 'Google Search'), ('Google-Extended', 'certain Gemini uses')]:
        decision, evidence = robots_rule(robots, url, agent) if robots is not None else ('unknown', 'No robots file was available for this check.')
        crawler.append({'agent': agent, 'purpose': purpose, 'decision': decision, 'evidence': evidence})
    return {'url': url, 'status_code': status, 'findings': findings, 'crawlers': crawler,
            'limitations': ['Observations are not proof of indexing, crawling, AI citations, search ranking, or accessibility compliance.', 'Crawler decisions use the checked robots file and may be unknown when its syntax is unsupported.']}


def audit(url: str) -> dict:
    deadline = time.monotonic() + 15
    target = validate_target(url)
    _, _, clean, _ = target
    parts = urlsplit(clean)
    robots_url = urlunsplit((parts.scheme, parts.netloc, '/robots.txt', '', ''))
    robots_response = fetch(robots_url, deadline=deadline, text_types=('text/plain',), target=target)
    robots = robots_response.body
    decision = robots_decision(robots, clean, USER_AGENT)
    if decision != 'allowed':
        raise AuditError('The site does not permit this checker, or its robots rules cannot be interpreted safely.')
    page = fetch(clean, deadline=deadline, text_types=('text/html', 'application/xhtml+xml'), target=target)
    # A 404 is sufficient for our own fetch decision but does not prove what
    # any particular crawler would do; show its policy as unknown.
    return analyze(page.body, page.url, robots=None if robots_response.status == 404 else robots, status=page.status, robots_header=page.robots_header)
