---
name: postman
description: Enrichir la collection Postman existante du backend-api avec la documentation et les scénarios vérifiés d’un endpoint ou d’un ticket.
metadata:
  source: backend-api/.claude/commands/postman.md
  migratedFrom: claude
  kind: command
---

# Documentation Postman

Utiliser ce skill quand l'utilisateur demande `/postman`, une collection Postman, ou la documentation d'un endpoint backend.

Argument attendu : un endpoint ou un ticket, par exemple `POST /auth/register` ou `JOB-94`. Une collection peut être fournie avec `--collection <chemin>`.

## Contexte du projet

- Collection Sovrum : https://blue-flare-706156.postman.co/workspace/JobAI-Plateform~fb7eef77-96f4-4e1c-9525-2bb73d0fdcaf/collection/14287755-68ec21c2-207f-4763-aaf7-aa931a955ca6
- Collection locale de référence fournie par Richardson : `/Users/rsantos/Downloads/API Documentation #reference.postman_collection.json`
- Copie versionnée du projet : `backend-api/docs/postman/API Documentation #reference.postman_collection.json`
- Backend local : `http://localhost:5001`
- Variable d'environnement Postman : `{{base_url}}`
- Authentification : Bearer `{{access_token}}` quand l'endpoint l'exige.

Avant de documenter, inspecter la route FastAPI, ses schemas Pydantic, ses dépendances d'authentification et ses tests. Ne pas inventer de champs, de statuts ou de scénarios.

## Source de vérité et enrichissement

### Priorité Postman Desktop

Lorsque Postman Desktop est disponible sur la machine, l’utiliser en priorité pour lire la collection cloud synchronisée et ses environnements. L’application expose le contexte le plus récent : dossiers, requêtes, scripts, variables, exemples, documentation et historique de la collection.

- Lecture : inspecter la collection et la requête cible dans l’application Postman.
- Mise à jour : modifier la requête existante dans Postman Desktop et enregistrer dans la collection uniquement après avoir vérifié la méthode, l’URL, les headers, le body et les tests.
- Export : exporter ensuite la collection v2.1 vers le fichier local de référence pour conserver un snapshot dans Git.
- Fallback : si Postman Desktop n’est pas accessible, utiliser le JSON local fourni avec `--collection`.
- Ne jamais supposer que le JSON local est à jour si la collection cloud est accessible.

Une modification dans Postman Desktop est une mutation externe de la collection partagée. Préparer et vérifier le changement avant de cliquer sur Save ; ne pas supprimer, renommer ou déplacer une requête sans demande explicite.

1. Si Postman Desktop est accessible, lire la collection cloud dans l’application.
2. Sinon, si `--collection` est fourni, utiliser ce fichier.
3. Sinon, utiliser la collection téléchargée si elle existe ; à défaut, utiliser la copie versionnée dans `backend-api/docs/postman/`.
4. Valider le JSON et le schéma Postman v2.1 avant toute modification ou export.
5. Rechercher d’abord une requête existante par dossier, méthode et chemin normalisé.
6. Mettre à jour la requête existante lorsqu’elle correspond ; ne pas créer de doublon.
7. Ajouter le nouvel endpoint dans le dossier fonctionnel existant (`Auth`, `User`, `Jobs`, `Search Agent`, `Subscription`, etc.).
8. Préserver les variables et conventions déjà utilisées par la collection (`baseUrl`, `Authorization`, `access_token`, etc.) ; ne pas renommer globalement une variable sans migration explicite.
9. Ajouter les scripts `pre-request` et `test` uniquement lorsqu’ils correspondent au contrat réel de l’API.
10. Produire une fiche Markdown liée au ticket dans `backend-api/docs/api/`.
11. Si le fichier source est dans `Downloads`, ne pas prétendre qu’il est versionné : proposer ou effectuer une copie dans `backend-api/docs/postman/` uniquement si l’utilisateur le demande.

Exemples :

```text
$backend-api-codex-workflows:postman JOB-155 --collection "/Users/rsantos/Downloads/API Documentation #reference.postman_collection.json"
$backend-api-codex-workflows:postman POST /api/v1/auth/linkedin/callback --collection "/Users/rsantos/Downloads/API Documentation #reference.postman_collection.json"
$backend-api-codex-workflows:postman JOB-155 --desktop
```

### Sécurité de la collection

- Ne jamais conserver de code OAuth réel, access token, refresh token, mot de passe ou cookie dans la collection versionnée.
- Remplacer les valeurs par `{{linkedin_code}}`, `{{access_token}}`, `{{password}}` ou une variable temporaire clairement identifiée.
- Les valeurs d’exemple doivent être synthétiques et révoquées si elles ont déjà été exposées.
- Signaler les secrets détectés avant de générer ou de publier la collection.

## Livrables obligatoires

Produire :

1. Une fiche Markdown lisible pour le ticket ou la spec.
2. Un bloc JSON importable au format Postman Collection v2.1.
3. Un scénario nominal et le principal scénario d'erreur ; ajouter un edge case lorsqu'il est confirmé par le code ou les tests.

### Fiche Markdown

```markdown
### [METHOD] /api/v1/[path]

**Description :** [une phrase]
**Auth :** [Bearer requis / Non requis]
**Content-Type :** [type réel]

#### Request

```json
{}
```

#### Réponses

| Status | Cas | Body |
|--------|-----|------|
| 2XX | Succès | `{ ... }` |
| 4XX | Erreur client | `{ "detail": "..." }` |
```

Inclure un exemple cURL, les variables `base_url` et `access_token`, et les scénarios de test Postman.

### JSON Postman

Le JSON doit être directement importable et utiliser les variables, jamais des URLs ou tokens hardcodés :

```json
{
  "name": "[METHOD] /api/v1/[path]",
  "request": {
    "method": "[METHOD]",
    "header": [],
    "url": {
      "raw": "{{base_url}}/api/v1/[path]",
      "host": ["{{base_url}}"],
      "path": ["api", "v1", "[path segments]"]
    }
  },
  "event": [
    {
      "listen": "test",
      "script": {
        "type": "text/javascript",
        "exec": ["pm.test('Status attendu', () => pm.expect(pm.response.code).to.be.oneOf([200]));"]
      }
    }
  ]
}
```

Adapter le body, les headers, le statut attendu et les assertions à l'endpoint réel. Utiliser `multipart/form-data` ou `application/x-www-form-urlencoded` quand le schema l'impose.

## Règles spécifiques

- Pour `/auth/token` et `/auth/register`, ajouter un test qui stocke `access_token` dans `pm.collectionVariables` si la réponse le fournit.
- Pour les cookies `httpOnly`, documenter que Postman utilise son cookie jar et que le suivi des redirections doit être activé.
- Utiliser les statuts réellement définis par la route et ses handlers ; ne pas supposer que tous les endpoints renvoient 201.
- Ne pas envoyer de commentaire Linear automatiquement. Fournir le texte du commentaire prêt à copier, sauf demande explicite d'utiliser un connecteur Linear.
- Ne pas remplacer la collection complète par un export partiel : fusionner l’endpoint documenté dans la collection existante.
- Avec `--desktop`, utiliser Postman Desktop pour lire et mettre à jour la collection cloud, puis exporter le snapshot local demandé.

Commentaire proposé :

```text
✅ Doc Postman générée pour [endpoint]
Collection : https://blue-flare-706156.postman.co/workspace/...
Scénarios : nominal · [erreur principale] · [edge case éventuel]
Variables requises : base_url · access_token
```
