import os
import unittest
from unittest.mock import patch
from Backend import public_browser as web


class PublicBrowserTests(unittest.TestCase):
    def test_private_reserved_and_mixed_dns(self):
        for ip in ('127.0.0.1','10.0.0.1','169.254.169.254','100.100.100.200',
                   '192.168.1.1','172.17.0.1','::1','fd00:ec2::254','224.0.0.1','192.0.0.9'):
            with self.subTest(ip=ip), patch.object(web.socket,'getaddrinfo',return_value=[
                    (0,0,0,'',('8.8.8.8',443)), (0,0,0,'',(ip,443))]):
                self.assertRaises(ValueError, web.Reader, 'https://example.org')

    def test_only_direct_web_urls(self):
        for url in ('file:///x','http://localhost','https://a@b.com','http://host.internal',
                    'http://example.com:8000','http://example.org/ a','http://127.1\\x'):
            self.assertRaises(ValueError,web.origin,url)

    def test_pin_limits_and_redirect(self):
        with patch.object(web,'resolve',return_value='8.8.8.8') as dns, patch.object(web.socket,'socket') as sock, patch.object(web.http.client,'HTTPConnection') as http:
            reader = web.Reader('http://example.org')
            for url,method in [('http://example.org','POST'),('http://other.org','GET'),('https://example.org','GET')]:
                self.assertRaises(ValueError,reader.fetch,url,method)
            sock.assert_not_called()
            response = http.return_value.getresponse.return_value
            response.status = 302
            self.assertRaises(ValueError,reader.fetch,'http://example.org','GET')
            sock.return_value.connect.assert_called_once_with(('8.8.8.8',80))
            response.status = 200
            response.getheader.return_value = 'identity'
            reader.remaining = 2
            response.read.return_value = b'abc'
            self.assertRaises(ValueError,reader.fetch,'http://example.org','GET')
            dns.assert_called_once()
            self.assertLessEqual(reader.remaining,0)

    def test_public_assets_only_and_pinned(self):
        with patch.object(web, 'resolve', side_effect=['8.8.8.8','1.1.1.1']) as dns, \
                patch.object(web.socket,'socket') as sock, patch.object(web.ssl,'create_default_context'), \
                patch.object(web.http.client,'HTTPConnection') as http:
            reader = web.Reader('https://example.org')
            url = 'https://cdn.example.org/style.css'
            for kind in ('script', 'document', 'xhr', 'fetch'):
                self.assertRaises(ValueError, reader.fetch, url, 'GET', kind)
            response = http.return_value.getresponse.return_value
            response.status = 200
            response.getheader.side_effect = lambda k,d: 'text/css' if k == 'Content-Type' else d
            response.read.return_value = b'body{color:red}'
            self.assertEqual(reader.fetch(url,'GET','stylesheet')['body'], response.read.return_value)
            self.assertRaises(ValueError, reader.fetch, url,'GET','image')
            sock.return_value.connect.assert_called_with(('1.1.1.1',443))
            self.assertEqual(dns.call_count, 2)

    def test_busy_slot_blocks_scan(self):
        import asyncio
        from Backend.capabilities import inspect_site
        with web.slot, patch.dict(os.environ,OMNI_PUBLIC_BROWSER='1',OMNI_CONTAINER_PILOT='1',OMNI_PILOT_ORIGIN=''):
            self.assertRaises(RuntimeError,asyncio.run,inspect_site('https://example.org'))
