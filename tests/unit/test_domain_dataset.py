"""Regression checks for domain boundaries and category-conflict handling."""
import json
import unittest
from pathlib import Path

from scripts.build_domain_dataset import (
    SuffixList, canonical_host, english_paths, homepage_host, host_name, map_curlie, resolve,
)


class DomainDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.taxonomy = json.loads((Path(__file__).resolve().parents[2] / "data/domains/taxonomy.json").read_text())
        cls.psl = SuffixList("com\nuk\nco.uk\n*.ck\n!www.ck\n// ===BEGIN PRIVATE DOMAINS===\nblogspot.com\n")

    def test_hostname_rejects_paths_ips_and_wildcards(self):
        for value in ["192.0.2.1", "*.example.com", "_wildcard_.ph", "example.com/path",
                      "example.com:443", "a..com", "-a.com", "a-.com", "localhost", "a.com?x=y"]:
            with self.subTest(value=value):
                self.assertIsNone(host_name(value))
        self.assertEqual(host_name("EXAMPLE.COM."), "example.com")

    def test_international_domains_are_not_transitionally_merged(self):
        self.assertEqual(host_name("faß.de"), "xn--fa-hia.de")
        self.assertNotEqual(host_name("faß.de"), host_name("fass.de"))

    def test_psl_wildcards_exceptions_and_private_boundaries(self):
        self.assertEqual(self.psl.registered("a.example.co.uk"), "example.co.uk")
        self.assertIsNone(self.psl.registered("co.uk"))
        self.assertEqual(self.psl.registered("a.b.ck"), "a.b.ck")
        self.assertIsNone(self.psl.registered("b.ck"))
        self.assertEqual(self.psl.registered("a.www.ck"), "www.ck")
        self.assertEqual(self.psl.registered("a.person.blogspot.com"), "person.blogspot.com")
        self.assertEqual(self.psl.registered("a.person.blogspot.com", False), "blogspot.com")

    def test_www_alias_does_not_merge_tenants_or_other_subdomains(self):
        self.assertEqual(canonical_host("www.example.com", self.psl), "example.com")
        self.assertEqual(canonical_host("mail.example.com", self.psl), "mail.example.com")
        self.assertEqual(canonical_host("www.blogspot.com", self.psl), "www.blogspot.com")

    def test_article_path_cannot_label_an_entire_site(self):
        for url in ["https://example.com/news/politics", "https://example.com/user/alice",
                    "https://example.com/?q=health", "https://example.com/#adult",
                    "ftp://example.com/", "https://example.com:8080/", "https://user@example.com/"]:
            with self.subTest(url=url):
                self.assertIsNone(homepage_host(url))
        self.assertEqual(homepage_host("https://www.example.com/en/"), "www.example.com")

    def test_translation_preserves_ambiguity_and_does_not_guess_descendants(self):
        translations = {"World/Deutsch/Computer": {"Computers"},
                        "World/Deutsch/Mehrdeutig": {"Business", "Shopping"}}
        self.assertEqual(english_paths("World/Deutsch/Computer/Unbekannt", translations)[0], ["Computers"])
        self.assertEqual(english_paths("World/Deutsch/Mehrdeutig", translations)[0], ["Business", "Shopping"])
        self.assertEqual(english_paths("World/Missing/Category", translations)[0], [])

    def test_geography_alone_does_not_become_a_subject(self):
        self.assertIsNone(map_curlie("Regional/Europe/France", self.taxonomy))
        self.assertEqual(map_curlie("Regional/Europe/France/Travel_and_Tourism/Hotels", self.taxonomy), "travel")

    def test_specific_prefixes_and_conflicts(self):
        self.assertEqual(map_curlie("Games/Gambling/Casinos", self.taxonomy), "gambling")
        self.assertEqual(map_curlie("Arts/Music/Bands_and_Artists", self.taxonomy), "arts_entertainment")
        self.assertEqual(resolve({"business", "finance"}, self.taxonomy), ("finance", "source_refined"))
        self.assertEqual(resolve({"adult", "education_research"}, self.taxonomy), ("unknown", "conflict"))
        self.assertEqual(resolve(set(), self.taxonomy), ("unknown", "unlabeled"))

    def test_taxonomy_maps_only_to_defined_non_unknown_categories(self):
        valid = set(self.taxonomy["categories"]) - {"unknown"}
        for mapping in ["curlie_prefixes", "ut1_categories"]:
            self.assertLessEqual(set(self.taxonomy[mapping].values()), valid)
        for key, values in self.taxonomy["resolution"]["refines"].items():
            self.assertIn(key, valid)
            self.assertNotIn(key, values)
            self.assertLessEqual(set(values), valid)

    def test_university_allowlist_is_not_an_education_label(self):
        # UT1 liste_bu includes general CDNs and Google assets, not just schools.
        self.assertNotIn("liste_bu", self.taxonomy["ut1_categories"])
        self.assertNotIn("malware", self.taxonomy["ut1_categories"])
        self.assertEqual(map_curlie("Computers/Internet/On_the_Web/Web_Applications/Video_Sharing/YouTube", self.taxonomy), "streaming")


if __name__ == "__main__":
    unittest.main()
