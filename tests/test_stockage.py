import json
import tempfile
import unittest
from pathlib import Path
from pn.stockage import Stockage

class StockageTests(unittest.TestCase):
    def test_cycle_de_vie_et_persistance(self):
        with tempfile.TemporaryDirectory() as td:
            store = Stockage(td)
            chat = store.nouveau_chat("Principal")
            store.apprendre(chat["id"], "Question ?", "Réponse.")
            store.ajouter_echange(chat["id"], "Question ?", "Réponse.", "test", 1.0)
            restored = Stockage(td)
            self.assertEqual(restored.chat(chat["id"])["name"], "Principal")
            self.assertEqual(len(restored.chat(chat["id"])["messages"]), 2)
            self.assertEqual(restored.fichier.stat().st_mode & 0o777, 0o600)
            store.renommer(chat["id"], "Renommé")
            store.supprimer_chat(chat["id"])
            self.assertEqual(store.chats(), [])

    def test_doublon_mis_a_jour_et_import_valide(self):
        with tempfile.TemporaryDirectory() as td:
            store = Stockage(td); chat = store.nouveau_chat()
            store.apprendre(chat["id"], "Question", "Une")
            _, cree = store.apprendre(chat["id"], "question", "Deux")
            self.assertFalse(cree)
            self.assertEqual(len(store.chat(chat["id"])["examples"]), 1)
            with self.assertRaises(ValueError):
                store.importer({"version": 4, "chats": [{"id": "../danger"}]})
            self.assertTrue((Path(td)/"petit-nuage.json").exists())

    def test_fichier_corrompu_n_est_pas_ecrase(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"petit-nuage.json"; path.write_text("{bad", encoding="utf-8")
            with self.assertRaises(ValueError):
                Stockage(td)
            self.assertEqual(path.read_text(encoding="utf-8"), "{bad")

if __name__ == "__main__":
    unittest.main()
