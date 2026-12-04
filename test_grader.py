import http.client
import json
import socket
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import grader
from grader import AuditError, Response, analyze, audit, public_address, robots_decision, validate_target
from server import Handler, SAMPLE_HTML, SAMPLE_ROBOTS, bounded_audit


def stalled_worker(send, url):
    time.sleep(2)


class GraderTests(unittest.TestCase):
    def test_rejects_private_and_transition_addresses(self):
        for ip in ('127.0.0.1', '10.0.0.5', '169.254.169.254', '::1', '::ffff:127.0.0.1', '100.64.0.1', '2002::1'):
            with self.subTest(ip=ip): self.assertFalse(public_address(ip))
        self.assertTrue(public_address('8.8.8.8'))

    def test_rejects_userinfo_and_private_or_mixed_dns(self):
        with self.assertRaises(AuditError): validate_target('https://user:secret@example.com/')
        for addresses in [('127.0.0.1',), ('8.8.8.8', '10.0.0.1')]:
            fake = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, 443)) for ip in addresses]
            with self.subTest(addresses=addresses), patch('grader.socket.getaddrinfo', return_value=fake), self.assertRaises(AuditError):
                validate_target('https://example.com/')

    def test_rejects_explicit_port_zero_before_dns(self):
        with patch('grader.socket.getaddrinfo') as resolve:
            with self.assertRaises(AuditError):
                validate_target('https://example.com:0/')
        resolve.assert_not_called()

    def test_dns_address_is_returned_for_pinned_transport(self):
        fake = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        with patch('grader.socket.getaddrinfo', return_value=fake):
            host, port, clean, addresses = validate_target('https://example.com/page')
        self.assertEqual((host, port, clean, addresses), ('example.com', 443, 'https://example.com/page', ['8.8.8.8']))

    def test_robots_blocks_or_marks_unsupported_rules_unknown(self):
        self.assertEqual(robots_decision('User-agent: *\nDisallow: /private', 'https://example.com/private', 'NeelakantaLabsBot'), 'blocked')
        self.assertEqual(robots_decision('User-agent: *\nDisallow: /*.pdf$', 'https://example.com/', 'NeelakantaLabsBot'), 'unknown')
        self.assertEqual(robots_decision(SAMPLE_ROBOTS, 'https://juniper.example/', 'GPTBot'), 'blocked')
        self.assertEqual(robots_decision('\ufeffUser-agent: *\nDisallow: /', 'https://example.com/', 'GPTBot'), 'blocked')
        rules = 'User-agent: *\nDisallow: /\nUser-agent: GPTBot\nAllow: /\nDisallow: /private\nUser-agent: GPTBot\nDisallow: /secret\n'
        self.assertEqual(robots_decision(rules, 'https://example.com/private', 'GPTBot'), 'blocked')
        self.assertEqual(robots_decision(rules, 'https://example.com/secret', 'GPTBot'), 'blocked')
        self.assertEqual(robots_decision('User-agent: Lens\nAllow: /\nUser-agent: *\nDisallow: /', 'https://example.com/', 'SiteLens'), 'unknown')
        self.assertEqual(robots_decision('User-agent: OtherBot\nDisallow: /*.pdf$\nUser-agent: *\nAllow: /', 'https://example.com/', 'GPTBot'), 'allowed')

    def test_whole_request_timeout_kills_worker(self):
        with self.assertRaisesRegex(AuditError, 'timed out'):
            bounded_audit('fictional', timeout=0.2, worker=stalled_worker)

    def test_analyze_is_factual_and_flags_bad_json(self):
        report = analyze(SAMPLE_HTML.replace('{"@context":', '{bad "@context":'), 'https://juniper.example/', robots=SAMPLE_ROBOTS)
        items = {x['label']: x for x in report['findings']}
        self.assertEqual(items['Page title']['status'], 'observed')
        self.assertEqual(items['Structured data']['status'], 'review')
        self.assertEqual(next(x for x in report['crawlers'] if x['agent'] == 'GPTBot')['decision'], 'blocked')
        self.assertEqual(items['Canonical link']['status'], 'review')
        self.assertEqual(items['Contact or enquiry link']['status'], 'observed')
        directives = next(x for x in analyze('<meta name="robots" content="none">', 'https://example.com', robots=None)['findings'] if x['label'] == 'Indexing directives')
        self.assertEqual(directives['status'], 'review')

    def test_blocked_robots_prevents_page_fetch(self):
        fake = ('example.com', 443, 'https://example.com/private', ['8.8.8.8'])
        robots = Response('https://example.com/robots.txt', 200, 'text/plain', 'User-agent: *\nDisallow: /private', '')
        with patch('grader.validate_target', return_value=fake), patch('grader.fetch', return_value=robots) as fetch:
            with self.assertRaises(AuditError): audit('https://example.com/private')
        self.assertEqual(fetch.call_count, 1)

    def test_page_and_policy_share_one_dns_validation(self):
        target = ('example.com', 443, 'https://example.com/', ['8.8.8.8'])
        replies = [Response('https://example.com/robots.txt', 200, 'text/plain', 'User-agent: *\nAllow: /', ''), Response('https://example.com/', 200, 'text/html', SAMPLE_HTML, '')]
        with patch('grader.validate_target', return_value=target) as validate, patch('grader.fetch', side_effect=replies) as get:
            audit('https://example.com/')
        self.assertEqual(validate.call_count, 1)
        self.assertEqual(get.call_args_list[0].kwargs['target'], target)
        self.assertEqual(get.call_args_list[1].kwargs['target'], target)

    def test_redirects_are_not_followed(self):
        class FakeResponse:
            status = 302
        class FakeConnection:
            def __init__(self, *args): pass
            def request(self, *args, **kwargs): pass
            def getresponse(self): return FakeResponse()
            def close(self): pass
        fake = ('example.com', 443, 'https://example.com/', ['8.8.8.8'])
        with patch('grader.validate_target', return_value=fake), patch('grader.PinnedHTTPS', FakeConnection):
            with self.assertRaisesRegex(AuditError, 'redirected'): grader.fetch('https://example.com/', deadline=grader.time.monotonic()+5, text_types=('text/html',))

    def test_incomplete_body_is_rejected(self):
        class FakeResponse:
            status = 200
            length = 10
            def getheader(self, name, default=''):
                return 'text/plain' if name == 'Content-Type' else default
            def read1(self, count): return b''
        class FakeConnection:
            sock = None
            def __init__(self, *args): pass
            def request(self, *args, **kwargs): pass
            def getresponse(self): return FakeResponse()
            def close(self): pass
        target = ('example.com', 443, 'https://example.com/robots.txt', ['8.8.8.8'])
        with patch('grader.validate_target', return_value=target), patch('grader.PinnedHTTPS', FakeConnection):
            with self.assertRaisesRegex(AuditError, 'incomplete'):
                grader.fetch('https://example.com/robots.txt', deadline=time.monotonic()+5, text_types=('text/plain',))

    def test_partial_content_is_rejected(self):
        class FakeResponse:
            status = 206
            def getheader(self, name, default=''):
                return 'text/plain' if name == 'Content-Type' else default
        class FakeConnection:
            def __init__(self, *args): pass
            def request(self, *args, **kwargs): pass
            def getresponse(self): return FakeResponse()
            def close(self): pass
        target = ('example.com', 443, 'https://example.com/robots.txt', ['8.8.8.8'])
        with patch('grader.validate_target', return_value=target), patch('grader.PinnedHTTPS', FakeConnection):
            with self.assertRaisesRegex(AuditError, 'partial'):
                grader.fetch('https://example.com/robots.txt', deadline=time.monotonic()+5, text_types=('text/plain',))


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def request(self, method, path, body=None, headers=None):
        port = self.server.server_port
        connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def test_sample_end_to_end(self):
        status, page = self.request('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn(b'Site Lens', page)
        status, body = self.request('GET', '/api/sample')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['url'], 'https://juniper.example/')

    def test_cross_origin_and_private_target_are_rejected(self):
        body = json.dumps({'url': 'http://127.0.0.1/'}).encode()
        status, _ = self.request('POST', '/api/audit', body, {'Content-Type': 'application/json', 'Origin': 'https://attacker.example'})
        self.assertEqual(status, 403)
        status, _ = self.request('POST', '/api/audit', body, {'Content-Type': 'application/json', 'Origin': f'http://127.0.0.1:{self.server.server_port}'})
        self.assertEqual(status, 400)

    def test_host_size_and_malformed_json_rejected(self):
        status, _ = self.request('GET', '/', headers={'Host': 'attacker.example'})
        self.assertEqual(status, 403)
        headers = {'Content-Type': 'application/json', 'Origin': f'http://127.0.0.1:{self.server.server_port}'}
        status, _ = self.request('POST', '/api/audit', b'x' * 4097, headers)
        self.assertEqual(status, 400)
        # json.loads can hit the runtime recursion limit even below the size cap.
        with patch('server.json.loads', side_effect=RecursionError):
            status, _ = self.request('POST', '/api/audit', b'[]', headers)
        self.assertEqual(status, 400)

    def test_successful_submission_route(self):
        body = json.dumps({'url': 'https://fictional.example/'}).encode()
        report = analyze(SAMPLE_HTML, 'https://fictional.example/', robots=SAMPLE_ROBOTS)
        with patch('server.bounded_audit', return_value=report):
            status, result = self.request('POST', '/api/audit', body, {'Content-Type': 'application/json', 'Origin': f'http://127.0.0.1:{self.server.server_port}'})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(result)['url'], 'https://fictional.example/')


if __name__ == '__main__': unittest.main()
