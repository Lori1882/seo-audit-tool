import unittest

from core.crawler import LinkAssetParser


class ParserTests(unittest.TestCase):
    def test_links_assets_canonical_noindex(self):
        parser = LinkAssetParser()
        parser.feed(
            '<a href="/a" rel="nofollow">A</a>'
            '<img src="/img.png">'
            '<link rel="canonical" href="https://example.com/a">'
            '<meta name="robots" content="noindex">'
        )
        self.assertEqual(parser.links, [("/a", True)])
        self.assertEqual(parser.assets, [("/img.png", "image")])
        self.assertEqual(parser.canonical, "https://example.com/a")
        self.assertTrue(parser.noindex)


if __name__ == "__main__":
    unittest.main()
