# Journal des modifications — Petit Nuage v3

## 28 décembre 2026 — v3

- Flux SSE connecté à une génération incrémentale token par token, avec cache KV borné; endpoint JSON conservé en fallback.
- Transformer causal configurable (couches, têtes, dimension, contexte), accumulation gradients, AMP optionnel, tokenizers char/BPE byte-level/word appris sur textes locaux. Aucun poids/corpus préentraîné ajouté.
- Ajouts de compétences: conversions d’unités étendues, températures, vitesses, pourcentages et calcul d’heure sans fuseau, en plus des outils fermés existants. Pas de devise ni d’évaluation arbitraire.
- UI actualisée: fragments SSE, rendu Markdown échappé, réglages de sampling, chats renommables/supprimables, import/export JSON.
- Défenses: IDs stricts anti-traversée, taille POST, rate-limit, CSRF, validation origine/hôte, jeton LAN optionnel, sauvegarde atomique avec rotation.
- Tests HTTP, SSE, compétences, tokenizers, sécurité et repli générateur étendus.

## Limites

Le générateur nécessite PyTorch et un checkpoint utilisateur; PyTorch absent du bac à sable, le test sampling est sauté. Aucun entraînement/checkpoint réel ni machine Arch réelle n’a été validé. HTTP LAN n’est pas chiffré.
