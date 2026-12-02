# Workflow Postman du backend

La skill Postman enrichit la collection existante du backend au lieu de générer une collection indépendante par ticket. Lorsque Postman Desktop est disponible, il constitue la source opérationnelle la plus récente ; le JSON local est un snapshot versionné.

## Collections

- Source de travail actuelle : `/Users/rsantos/Downloads/API Documentation #reference.postman_collection.json`
- Copie versionnée du projet : `backend-api/docs/postman/API Documentation #reference.postman_collection.json`
- Collection distante : [JobAI Platform — API Documentation](https://blue-flare-706156.postman.co/workspace/JobAI-Plateform~fb7eef77-96f4-4e1c-9525-2bb73d0fdcaf/collection/14287755-68ec21c2-207f-4763-aaf7-aa931a955ca6)

Postman Desktop est actuellement accessible sur la machine, connecté au workspace `JobAI Plateform`, avec la collection `API Documentation #reference` et les environnements `Local`, `Beta` et `Production`.

## Invocation

```text
$backend-api-codex-workflows:postman JOB-155 --collection "/Users/rsantos/Downloads/API Documentation #reference.postman_collection.json"
$backend-api-codex-workflows:postman JOB-155 --desktop
```

La skill inspecte le code FastAPI, les schemas, les tests et la collection avant d’ajouter ou de mettre à jour une requête. Avec `--desktop`, elle lit et met à jour la collection dans Postman Desktop, puis peut exporter un snapshot local. Elle évite les doublons et respecte les dossiers existants.

## Règles de mise à jour

1. Identifier la requête par méthode et chemin.
2. Réutiliser le dossier fonctionnel existant.
3. Conserver les variables déjà utilisées, notamment `baseUrl` et `Authorization`.
4. Ajouter les tests Postman correspondant aux statuts réellement renvoyés.
5. Générer la documentation Markdown dans `backend-api/docs/api/`.
6. Reporter le ticket Linear dans la description de la requête ou du dossier.

## Stratégie recommandée

1. Lire dans Postman Desktop.
2. Vérifier le contrat dans le code et les tests backend.
3. Mettre à jour la requête existante dans Postman Desktop.
4. Enregistrer la collection partagée après vérification.
5. Exporter un snapshot v2.1 dans `backend-api/docs/postman/` si le changement doit être versionné.
6. Générer la fiche Markdown dans `backend-api/docs/api/`.

## Sécurité

La collection téléchargée peut contenir des valeurs sensibles historiques. Avant de la versionner ou de la publier, remplacer tout code OAuth, token, mot de passe ou cookie par une variable Postman. Les secrets ne doivent jamais apparaître dans Git, une PR ou une documentation.

## Résultat attendu

Chaque ajout doit fournir :

- la requête dans la collection principale ;
- les variables nécessaires ;
- un scénario nominal ;
- le principal scénario d’erreur ;
- un edge case confirmé par le code ou les tests ;
- une fiche Markdown liée au ticket.
