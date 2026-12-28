# Guide Arch Linux — Petit Nuage v3

## Installation

Décompresser l’archive, puis lancer `./verifier_arch.sh`, `./installer_arch.sh` et `./lancer_arch.sh`. L’interface locale est à `http://127.0.0.1:8765`; arrêt par Ctrl+C. Python est requis. L’installateur ne télécharge aucun modèle.

## Fonctionnement, flux et interface

Le chat appris est un rappel des réponses que vous enseignez dans ce chat isolé. Il s’abstient quand il n’a pas de réponse assez proche; ce n’est pas un modèle génératif. La démo est une logique déterministe. L’endpoint `/api/chat/stream` répond en événements SSE et l’interface affiche les fragments au fil de l’eau; `/api/chat` reste disponible pour les clients sans streaming. La génération du Transformer est token par token.

Thèmes sombre/clair/terminal, panneau de réglages, température/top-k/top-p, recherche mémoire, renommage/suppression des chats et import/export JSON sont disponibles. Le Markdown affiché est échappé, sans HTML actif. Les paramètres d’interface sont conservés en localStorage.

## Générateur facultatif

Installer PyTorch de façon indépendante, puis fournir des textes `.txt` UTF‑8 dont les droits d’utilisation sont vérifiés : `./entrainer.sh ~/mes-textes 1000 micro`. Le script demande confirmation et ne prend que les fichiers directs. Aucun corpus n’est fourni. Le Transformer est initialisé aléatoirement. Réglages avancés :

```sh
python entrainer.py --data-dir ~/mes-textes --steps 1000 --preset petit --tokenizer bpe --dimension 96 --heads 4 --layers 3 --context 128 --grad-accum 4 --mixed-precision auto
```

Tokenizers : `char` (défaut), `bpe` et `word`, tous appris localement. AMP est conditionnel aux capacités matérielles. Un cache KV borné accélère la génération token par token. Sans PyTorch/checkpoint valide, la réponse indique sans ambiguïté l’indisponibilité. La qualité reste expérimentale et non garantie.

## Compétences et données

Compétences locales bornées : calcul, conversions étendues dont températures, pourcentage, dates, addition d’heure sans fuseau, dés, bases, comptage, conseils orthographiques, notes et rappels. Les minuteurs ne notifient pas le système. Aucune devise, commande shell, `eval`, sudo ou exécution de code. Données locales non chiffrées; les sauvegardes/exportations peuvent contenir des informations privées.

## Sécurité réseau

Boucle locale par défaut. LAN uniquement par option et jeton d’accès; HTTP non chiffré ne convient pas à Internet/public. POST : limite 16 Ko, 60/minute/IP, CSRF, validation d’origine/hôte. Les IDs sont restreints, et les sauvegardes JSON sont atomiques avec copies tournantes. PC : allowlist et confirmation, local seulement. Mode téléphone : aucune route PC. Web opt-in uniquement.

## Tests

Exécuter `python -m unittest discover -s tests -v`. Les essais logiciels ne certifient pas une machine Arch particulière. En l’absence de PyTorch, le test dépendant est sauté.
