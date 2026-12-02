---
name: tdd
description: Exécuter un cycle TDD complet pour une entité, un use case, un adaptateur ou une route du backend-api.
metadata:
  source: "backend-api/.claude/commands/tdd.md"
  migratedFrom: "claude"
  kind: "command"
---

# TDD

Codex port of Claude command `backend-api/.claude/commands/tdd.md`.

Invocation: `/tdd [arguments]`.

Codex adaptation rules:
- Treat `$ARGUMENTS`, `$1`, `$2`, etc. as the user's supplied arguments or request text.
- Treat Claude `@path` references as files to read from the current repo or workspace; if the exact relative path does not resolve, locate the nearest matching file before proceeding.
- Execute shell examples only when they are relevant to the user's current request and safe under the active Codex approval policy.
- Keep outputs, reports, and generated files in the paths requested below unless the user directs otherwise.

---

Avant de concevoir, lire `../../../../UBIQUITOUS_LANGUAGE.md` depuis ce fichier de skill et utiliser son vocabulaire exact.

Cible TDD : $ARGUMENTS

---

## Règles absolues — Backend Sovrum

- Domain = ZÉRO import framework (pas SQLAlchemy, pas FastAPI, pas Pydantic)
- Test AVANT le code — jamais l'inverse
- Nom de test = comportement attendu, pas l'implémentation
- Fakes in-memory dans tests/fakes/<bounded-context>/

Mapping layer → fichier de test :
- domain/*       → tests/domain/<bc>/test_<name>.py
- application/*  → tests/application/<bc>/test_<name>.py
- infrastructure/* → tests/infrastructure/<bc>/test_<name>.py
- presentation/* → tests/presentation/api/v1/test_<name>_routes.py

---

## Étape 1 — RED : écrire les tests

Génère le fichier de test complet.
Les tests doivent ÉCHOUER à ce stade.

Structure :

```python
"""
Tests TDD pour [Nom]
Bounded Context : [...]
 Layer : [domain | application | infrastructure | presentation]
"""
import pytest
# Pour application : from tests.fakes.<bc>.in_memory_<repo> import InMemory<Repo>


class Test<Name>:

    def test_<comportement_nominal>(self):
        """[Description lisible — ce que le système DOIT faire]"""
        # Arrange
        # Act
        # Assert

    def test_<cas_erreur>(self):
        """[Description de l'erreur attendue]"""

    def test_<edge_case>(self):
        """[Description de l'edge case]"""
```

---

## Étape 2 — GREEN : implémentation minimale

Génère l'implémentation la plus simple possible pour faire passer les tests.
KISS : pas de sur-ingénierie.

---

## Étape 3 — REFACTOR

Propose les refactors sans changer le comportement.
Vérifier : noms alignés sur UBIQUITOUS_LANGUAGE.md, SOLID, DRY.

---

## Étape 4 — Validation

```bash
cd ~/Lab/jobai/backend-api
poetry run pytest tests/<layer>/<bc>/test_<name>.py -v
```

Si la cible est `presentation/`, vérifier aussi le contrat HTTP et produire la documentation Postman correspondante avec le skill `postman`.
