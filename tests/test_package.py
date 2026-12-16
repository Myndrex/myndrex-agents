import unittest

import myndrex_agents


class PackageTests(unittest.TestCase):
    def test_distribution(self) -> None:
        self.assertEqual(myndrex_agents.__version__, "0.1.0")
