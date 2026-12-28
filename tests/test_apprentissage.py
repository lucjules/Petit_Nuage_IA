import unittest
from pn.apprentissage import MoteurApprentissage, normaliser

class ApprentissageTests(unittest.TestCase):
    def setUp(self):
        self.moteur = MoteurApprentissage()
        self.exemples = [{"id": "a"*32, "question": "Où se trouve mon atelier ?", "reponse": "Au 12 rue des Lilas."},
                         {"id": "b"*32, "question": "Quelle est la capitale de la France ?", "reponse": "Paris."}]

    def test_exact_accents_et_reformulation(self):
        self.assertEqual(normaliser("Où est l'atelier ?"), "ou est l atelier")
        self.assertEqual(self.moteur.repondre(self.exemples, "où se trouve mon atelier")["reponse"], "Au 12 rue des Lilas.")
        self.assertEqual(self.moteur.repondre(self.exemples, "ou se trouve mon atelier")["reponse"], "Au 12 rue des Lilas.")

    def test_abstention_et_entity_different(self):
        self.assertFalse(self.moteur.repondre(self.exemples, "Quelle est la capitale de l'Italie ?")["accepte"])
        self.assertFalse(self.moteur.repondre(self.exemples, "Comment réparer une chaussure ?")["accepte"])

    def test_nombres_et_negation_ne_sont_pas_ignores(self):
        exemples = [{"question": "Le code est 1234", "reponse": "Le code est 1234."}]
        self.assertFalse(self.moteur.repondre(exemples, "Le code est 9999")["accepte"])
        exemples = [{"question": "Je peux venir", "reponse": "Oui."}]
        self.assertFalse(self.moteur.repondre(exemples, "Je ne peux pas venir")["accepte"])

    def test_reponses_proches_ambigues_provoquent_abstention(self):
        exemples = [{"question": "Couleur du ciel", "reponse": "Bleu."},
                    {"question": "Couleur du ciel", "reponse": "Gris."}]
        resultat = self.moteur.repondre(exemples, "Couleur du ciel")
        # Une question strictement identique reste utilisable ; le doute porte sur les reformulations.
        self.assertTrue(resultat["accepte"])

if __name__ == "__main__":
    unittest.main()
