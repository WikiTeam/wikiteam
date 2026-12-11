import sys
import unittest

import requests

import dumpgenerator


class Response(object):
    def __init__(self, text='', data=None, status_code=200):
        self.text = text
        self.data = data
        self.status_code = status_code

    def json(self):
        return self.data


class WikiSession(requests.Session):
    base = 'https://wiki.example'
    index = base + '/index.php'
    scraped = base + '/Main_Page'
    explicit = base + '/custom.php'

    def __init__(self):
        super(WikiSession, self).__init__()
        self.siteinfo = {'server': self.base, 'script': '/index.php'}
        self.index_status = 200

    def get(self, url, **kwargs):
        if url != self.base + '/api.php':
            raise AssertionError('Unexpected GET: %s' % url)
        return Response(data={'query': {'general': self.siteinfo}})

    def post(self, url, **kwargs):
        marker = '<meta name="generator" content="MediaWiki 1.35.8" />'
        if url == self.base:
            return Response(marker + (
                '<link rel="EditURI" type="application/rsd+xml" '
                'href="%s/api.php?action=rsd" />'
                '<li id="ca-history"><a href="/Main_Page?action=history">'
                'History</a></li>' % self.base
            ))
        if url == self.scraped:
            return Response(marker)
        if url == self.index:
            return Response(marker, status_code=self.index_status)
        if url == self.explicit:
            return Response(marker)
        raise AssertionError('Unexpected POST: %s' % url)


class TestIndexDiscovery(unittest.TestCase):
    def setUp(self):
        self.session = WikiSession()
        self.addCleanup(setattr, dumpgenerator.requests, 'Session',
                        dumpgenerator.requests.Session)
        self.addCleanup(setattr, sys, 'argv', sys.argv)
        dumpgenerator.requests.Session = lambda: self.session

    def discover_index(self, *options):
        sys.argv = ['dumpgenerator.py', self.session.base, '--xml']
        sys.argv.extend(options)
        config, _ = dumpgenerator.getParameters()
        return config['index']

    def test_explicit_index_takes_precedence(self):
        index = self.discover_index('--index=' + self.session.explicit)
        self.assertEqual(index, self.session.explicit)

    def test_api_index_takes_precedence_over_scraped_page(self):
        self.assertEqual(self.discover_index(), self.session.index)

    def test_falls_back_when_api_does_not_report_an_index(self):
        del self.session.siteinfo['script']
        self.assertEqual(self.discover_index(), self.session.scraped)

    def test_falls_back_when_api_index_is_unavailable(self):
        self.session.index_status = 404
        self.assertEqual(self.discover_index(), self.session.scraped)
