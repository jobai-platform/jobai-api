# JOB-144 — Authentification email et LinkedIn

Variables Postman requises : `base_url` (par défaut `http://localhost:5001`), `auth_email`, `password`, `access_token`, `linkedin_api_redirect_uri`, `linkedin_frontend_redirect_uri`, `linkedin_state` et `linkedin_code`.

Les endpoints `register`, `token` et LinkedIn déposent le refresh token dans le cookie `refresh_token` (`HttpOnly`, `Secure`, `SameSite=Lax`, durée 7 jours). Postman doit conserver son cookie jar et suivre les redirections. Le refresh token n’est jamais renvoyé dans le JSON.

## Endpoints

### POST /api/v1/auth/register

**Description :** crée un Candidate Freemium et émet un access token.
**Auth :** non requise
**Content-Type :** `application/json`

#### Request

```json
{
  "email": "candidate@example.com",
  "username": "candidate",
  "password": "SecurePass1!",
  "first_name": "Thomas",
  "last_name": "Dupont"
}
```

#### Réponses

| Status | Cas | Body |
|---|---|---|
| 201 | Candidate créé | `{ "user": { ... }, "access_token": "...", "token_type": "Bearer" }` |
| 409 | Email ou username déjà utilisé | `{ "code": "user_already_exists", "detail": "..." }` |
| 422 | Email, identité ou mot de passe D4 invalide | `{ "code": "validation_error", "detail": "Request validation failed", "errors": [...] }` |

```bash
curl --request POST "{{base_url}}/api/v1/auth/register" \
  --header 'Content-Type: application/json' \
  --data '{"email":"candidate@example.com","username":"candidate","password":"SecurePass1!","first_name":"Thomas","last_name":"Dupont"}'
```

Le pre-request script génère `auth_email`. Le test Postman vérifie `201`, l’access token, l’absence de `refresh_token` dans le body et stocke `access_token` dans `pm.collectionVariables`.

### POST /api/v1/auth/token

**Description :** authentifie un Candidate avec le flux OAuth2 password.
**Auth :** non requise
**Content-Type :** `application/x-www-form-urlencoded`

#### Request

```text
username=candidate@example.com&password=SecurePass1!
```

#### Réponses

| Status | Cas | Body |
|---|---|---|
| 200 | Authentification réussie | `{ "access_token": "...", "token_type": "Bearer" }` |
| 401 | Identifiants invalides | `{ "code": "invalid_credentials", "detail": "Invalid email or password" }` |

```bash
curl --request POST "{{base_url}}/api/v1/auth/token" \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'username=candidate@example.com' \
  --data-urlencode 'password=SecurePass1!'
```

Le login réutilise `{{auth_email}}` généré par la requête register. Le test Postman exige `200`, vérifie l’access token, l’absence de `refresh_token` dans le body et met à jour `access_token`.

### GET /api/v1/auth/linkedin

**Description :** construit l’URL d’autorisation LinkedIn et génère un état CSRF.
**Auth :** non requise
**Content-Type :** aucun

#### Request

```text
GET {{base_url}}/api/v1/auth/linkedin?redirect_uri={{linkedin_api_redirect_uri}}
```

#### Réponses

| Status | Cas | Body |
|---|---|---|
| 200 | URL générée | `{ "authorization_url": "https://www.linkedin.com/...", "state": "..." }` |
| 400 | Redirect URI non autorisée | `{ "code": "invalid_redirect_uri", "detail": "..." }` |

```bash
curl --get "{{base_url}}/api/v1/auth/linkedin" \
  --data-urlencode "redirect_uri={{linkedin_api_redirect_uri}}"
```

Stocker `state` dans `linkedin_state` et conserver le cookie `linkedin_oauth_state` dans le cookie jar Postman. L’URI envoyée au callback POST doit être exactement la même que celle utilisée pour démarrer OAuth.

Pour Postman, utiliser `linkedin_api_redirect_uri`. Pour le frontend, utiliser `linkedin_frontend_redirect_uri` lorsqu’il démarre OAuth dans le navigateur, puis transmettre cette même URI au callback API.

### POST /api/v1/auth/linkedin/callback

**Description :** échange le code LinkedIn contre des tokens et crée ou retrouve le Candidate.
**Auth :** non requise
**Content-Type :** `application/json`

#### Request

```json
{
  "code": "{{linkedin_code}}",
  "redirect_uri": "{{linkedin_api_redirect_uri}}",
  "state": "{{linkedin_state}}"
}
```

#### Réponses

| Status | Cas | Body |
|---|---|---|
| 200 | Callback accepté | `{ "access_token": "...", "is_new_user": true, "token_type": "Bearer" }` |
| 401 | Code/provider LinkedIn invalide | `{ "code": "linkedin_auth_failed", "detail": "..." }` |
| 409 | Email déjà utilisé par un compte password | `{ "code": "email_already_used", "detail": "..." }` |
| 400 | State absent du cookie ou différent | `{ "detail": "Invalid LinkedIn OAuth state" }` |
| 422 | Code, redirect URI ou state manquant | `{ "code": "validation_error", "detail": "Request validation failed", "errors": [...] }` |

```bash
curl --request POST "{{base_url}}/api/v1/auth/linkedin/callback" \
  --header 'Content-Type: application/json' \
  --data '{"code":"{{linkedin_code}}","redirect_uri":"{{linkedin_api_redirect_uri}}","state":"{{linkedin_state}}"}'
```

Le test Postman vérifie `200`, `is_new_user`, l’access token et le cookie refresh sans exposer le refresh token dans le body. Pour le flux frontend, remplacer `linkedin_api_redirect_uri` par `linkedin_frontend_redirect_uri` après récupération du code et du state côté frontend.

### GET /api/v1/auth/linkedin/callback

**Description :** helper de développement qui retourne le code OAuth, la redirect URI configurée et le `state` reçu afin de préparer la requête callback dans Postman.
**Auth :** non requise
**Content-Type :** aucun

#### Request

```text
GET {{base_url}}/api/v1/auth/linkedin/callback?code={{linkedin_code}}&state={{linkedin_state}}
```

#### Réponse

| Status | Cas | Body |
|---|---|---|
| 200 | Code et state reçus | `{ "code": "...", "redirect_uri": "...", "state": "..." }` |
| 422 | Code manquant | `{ "code": "validation_error", "detail": "Request validation failed", "errors": [...] }` |

Le test Postman vérifie le code, le `state` retourné et la redirect URI, puis stocke le code dans `linkedin_code`.

## Scénarios Postman

1. Nominal Postman : démarrer OAuth avec `linkedin_api_redirect_uri`, conserver le cookie d’état, puis appeler le callback API.
2. Nominal frontend : démarrer OAuth avec `linkedin_frontend_redirect_uri`, récupérer code/state côté frontend, puis appeler le même callback API avec cette URI.
3. Erreur principale : callback avec un state différent retourne `400`; le use case n’est pas appelé.
4. Edge case confirmé : callback LinkedIn avec email password existant retourne `409 email_already_used`.

Collection importable : [`postman-job-144-auth.collection.json`](postman-job-144-auth.collection.json)

Commentaire prêt à copier :

```text
✅ Doc Postman générée pour JOB-144 — register/login email et LinkedIn OAuth
Collection : https://blue-flare-706156.postman.co/workspace/JobAI-Plateform~fb7eef77-96f4-4e1c-9525-2bb73d0fdcaf/collection/14287755-68ec21c2-207f-4763-aaf7-aa931a955ca6
Scénarios : nominal · credentials invalides · mot de passe faible / collision email LinkedIn
Variables requises : base_url · auth_email · password · access_token · linkedin_api_redirect_uri · linkedin_frontend_redirect_uri · linkedin_state · linkedin_code
```
