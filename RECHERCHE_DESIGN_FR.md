# Recherche et décisions de conception — Petit Nuage v3

## Priorités

Petit Nuage préfère la maîtrise locale, l’abstention et la transparence à une apparence d’intelligence. Il n’inclut ni poids préentraînés, ni corpus, ni dialogues synthétiques. Le petit modèle est entraîné de zéro sur les seuls fichiers autorisés par l’utilisateur.

## Architecture

Serveur Python standard-library avec UI statique, corpus utilisateur facultatif et stockage local. Le mode enseigné reste l’expérience par défaut. Le Transformer causal PyTorch utilise blocs d’attention, dimensions configurables et cache clé/valeur à fenêtre bornée en génération. L’entraînement offre accumulation de gradients et AMP optionnel; le tokenizer char est la voie stable, BPE byte-level et tokenizer mots sont des choix expérimentaux. Les vocabularies sont ajustés sur les données locales, sans ressources téléchargées.

## Diffusion progressive

SSE transporte des événements JSON encodés sur `text/event-stream`; les compétences et réponses déterministes fragmentent leur texte, alors que la génération utilise le prochain token directement et vide les événements au fur et à mesure. Un endpoint JSON classique demeure pour compatibilité. Une coupure client n’annule pas nécessairement l’entraînement/calcul CPU déjà engagé.

## Compétences sûres

Calcul syntaxiquement restreint par AST et bornes numériques; conversions par dictionnaire explicite; dates, pourcentages, temps, bases, dés, mots, suggestions orthographiques, notes/rappels. Pas de devises ni de taux externes. Aucun shell, `eval`, `exec`, sudo, accès arbitraire au système ou effet PC implicite.

## Sécurité et données

Loopback est le défaut; mode LAN demande authentification par jeton et reste en HTTP, à réserver au réseau privé. Limites de taille et débit, vérification CSRF/origine/hôte et validation d’ID de chat. Sauvegardes atomiques à copies tournantes. Actions PC allowlistées, locales et confirmées; aucune route PC en mode téléphone. Le web est opt-in et révèle le prompt au fournisseur. JSON et checkpoint sont stockés en clair.

## Validation

Suite `unittest`, contrôles HTTP et auto-test non destructif. Tests du générateur réels, GPU, entraînement et compatibilité Arch réelle nécessitent PyTorch/matériel système hors sandbox. Mesures de loss/perplexité ne mesurent pas exactitude ni utilité conversationnelle.
