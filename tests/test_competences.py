import unittest
from pn.competences import calculer, convertir, traiter

class CompetencesTests(unittest.TestCase):
    def test_calcul_borne(self):
        self.assertEqual(calculer("(2+3)*4"), 20)
        for expression in ("__import__('os')", "2**999", "9**9**9", "1/0"):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                calculer(expression)

    def test_conversions_y_compris_temperatures(self):
        self.assertEqual(convertir(1, "km", "m"), 1000)
        self.assertAlmostEqual(convertir(32, "°f", "°c"), 0)
        self.assertAlmostEqual(convertir(0, "c", "k"), 273.15)
        self.assertAlmostEqual(convertir(212, "f", "f"), 212)
        self.assertAlmostEqual(convertir(1, "km/h", "m/s"), 1/3.6)

    def test_commandes(self):
        self.assertIn("20", traiter("calcule (2+3)*4"))
        self.assertIn("20", traiter("pourcentage 25% de 80"))
        self.assertIn("3", traiter("combien de mots dans petit nuage local"))
        self.assertIn("total", traiter("lance 2d6+3"))
        self.assertIsNone(traiter("une conversation ordinaire"))

if __name__ == "__main__":
    unittest.main()
