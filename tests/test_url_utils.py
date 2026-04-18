import unittest

from core.url_tools import ensure_start_url, normalize_host, normalize_url


class UrlUtilsTests(unittest.TestCase):
    def test_ensure_start_url_adds_https(self):
        self.assertEqual(ensure_start_url("example.com"), "https://example.com")

    def test_normalize_host(self):
        self.assertEqual(normalize_host("WWW.Example.COM"), "example.com")

    def test_normalize_url(self):
        out = normalize_url("https://example.com/base", "../a?utm_source=x&b=2")
        self.assertEqual(out, "https://example.com/a?b=2")


if __name__ == "__main__":
    unittest.main()
