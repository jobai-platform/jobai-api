---
name: ddd-check
description: Vérifier qu'un fichier respecte les règles DDD et l'architecture hexagonale du backend-api.
metadata:
  source: "backend-api/.claude/commands/ddd-check.md"
  migratedFrom: "claude"
  kind: "command"
---

# DDD Check

Codex port of Claude command `backend-api/.claude/commands/ddd-check.md`.

Invocation: `/ddd-check [arguments]`.

Codex adaptation rules:
- Treat `$ARGUMENTS`, `$1`, `$2`, etc. as the user's supplied arguments or request text.
- Treat Claude `@path` references as files to read from the current repo or workspace; if the exact relative path does not resolve, locate the nearest matching file before proceeding.
- Execute shell examples only when they are relevant to the user's current request and safe under the active Codex approval policy.
- Keep outputs, reports, and generated files in the paths requested below unless the user directs otherwise.

---

Avant l'analyse, lire `../../../../UBIQUITOUS_LANGUAGE.md` depuis ce fichier de skill et appliquer son vocabulaire.

Fichier à vérifier : $ARGUMENTS

---

## Checklist Domain (app/domain/)

- [ ] Zéro import SQLAlchemy
- [ ] Zéro import FastAPI
- [ ] Zéro import Pydantic
- [ ] Noms alignés sur UBIQUITOUS_LANGUAGE.md
- [ ] Règles métier dans les entités, pas dans les use cases
- [ ] Value Objects immutables (pas de setter public)
- [ ] Exceptions domain custom (pas HTTPException)

## Checklist Application (app/application/)

- [ ] Zéro logique métier (délègue au domain)
- [ ] Utilise uniquement des ports (ABC), jamais les implémentations concrètes
- [ ] Command/Query clairement nommés
- [ ] Résultat typé (pas de dict brut)

## Checklist Infrastructure (app/infrastructure/)

- [ ] Implémente exactement UN port défini en application
- [ ] Mapping domain entity ↔ SQLAlchemy model explicite
- [ ] Exceptions domain, pas d'exceptions SQLAlchemy qui fuient

## Checklist Presentation (app/presentation/)

- [ ] Zéro logique métier
- [ ] Appelle uniquement des use cases
- [ ] Mapper domain → DTO dans mappers/
- [ ] Schema Pydantic dans schemas/
- [ ] Status codes HTTP corrects (200/201/400/401/403/404/422)

---

Rapport final : violations trouvées (avec numéro de ligne) + correction suggérée.
