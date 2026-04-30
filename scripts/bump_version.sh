#!/usr/bin/env bash
# bump_version.sh — edgesync release helper
# Usage: bash scripts/bump_version.sh 1.2.3
# To release: git push origin main --tags

set -euo pipefail

# ── Farben ────────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

ok()   { echo -e "${GREEN}✓${NC} $1"; }
err()  { echo -e "${RED}✗ ERROR:${NC} $1" >&2; exit 1; }
warn() { echo -e "${YELLOW}!${NC} $1"; }
info() { echo -e "  $1"; }

# ── Argument prüfen ───────────────────────────────────────────────────────────
[[ $# -eq 1 ]] || err "Usage: bash scripts/bump_version.sh X.Y.Z"

VERSION="$1"

# Semver-Format validieren (MAJOR.MINOR.PATCH, nur Zahlen)
if ! [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    err "Version '$VERSION' ist kein gültiges semver Format (erwartet: X.Y.Z)"
fi

echo ""
echo "=== edgesync Release: v${VERSION} ==="
echo ""

# ── Voraussetzungen prüfen ────────────────────────────────────────────────────

# Git installiert?
command -v git >/dev/null 2>&1 || err "git ist nicht installiert"

# Im richtigen Verzeichnis? (pyproject.toml muss vorhanden sein)
[[ -f "pyproject.toml" ]] || err "pyproject.toml nicht gefunden. Skript im Projektroot ausführen."
[[ -f "CHANGELOG.md" ]] || err "CHANGELOG.md nicht gefunden."
[[ -f "src/edgesync/__init__.py" ]] || err "src/edgesync/__init__.py nicht gefunden."

# Auf develop Branch?
CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
if [[ "$CURRENT_BRANCH" != "develop" ]]; then
    err "Aktueller Branch ist '$CURRENT_BRANCH', erwartet 'develop'. Wechsle mit: git checkout develop"
fi
ok "Branch: develop"

# Keine uncommitted changes?
if ! git diff --quiet || ! git diff --cached --quiet; then
    err "Es gibt uncommitted Änderungen. Erst committen: git add . && git commit -m '...'"
fi
ok "Arbeitsverzeichnis sauber"

# Remote aktuell?
git fetch origin develop --quiet
LOCAL=$(git rev-parse HEAD)
REMOTE=$(git rev-parse origin/develop)
if [[ "$LOCAL" != "$REMOTE" ]]; then
    err "Lokaler develop ist nicht synchron mit origin/develop. Erst: git pull origin develop"
fi
ok "develop ist aktuell mit origin"

# Tag existiert noch nicht?
if git tag | grep -q "^v${VERSION}$"; then
    err "Tag v${VERSION} existiert bereits. Andere Versionsnummer wählen."
fi
ok "Tag v${VERSION} ist noch nicht vergeben"

# [Unreleased] Sektion in CHANGELOG vorhanden und nicht leer?
if ! grep -q "## \[Unreleased\]" CHANGELOG.md; then
    err "CHANGELOG.md enthält keine '## [Unreleased]' Sektion."
fi

# Prüfen ob [Unreleased] tatsächlich Inhalt hat (nicht direkt gefolgt von ## [)
UNRELEASED_CONTENT=$(awk '/## \[Unreleased\]/{found=1; next} found && /^## \[/{exit} found{print}' CHANGELOG.md | grep -v '^[[:space:]]*$' || true)
if [[ -z "$UNRELEASED_CONTENT" ]]; then
    warn "CHANGELOG.md [Unreleased] Sektion scheint leer zu sein."
    read -rp "  Trotzdem fortfahren? (j/N): " CONFIRM
    [[ "$CONFIRM" =~ ^[jJ]$ ]] || err "Abgebrochen. Bitte CHANGELOG.md aktualisieren."
fi
ok "CHANGELOG.md [Unreleased] hat Inhalt"

# Aktuelle Version aus pyproject.toml lesen
CURRENT_VERSION=$(grep '^version = ' pyproject.toml | sed 's/version = "\(.*\)"/\1/')
info "Aktuelle Version: ${CURRENT_VERSION}"
info "Neue Version:     ${VERSION}"
echo ""

# Bestätigung
read -rp "Release v${VERSION} erstellen? (j/N): " CONFIRM
[[ "$CONFIRM" =~ ^[jJ]$ ]] || { echo "Abgebrochen."; exit 0; }
echo ""

# ── Dateien aktualisieren ─────────────────────────────────────────────────────

# pyproject.toml
if [[ "$(uname)" == "Darwin" ]]; then
    # macOS braucht leeres '' bei sed -i
    sed -i '' "s/^version = \"${CURRENT_VERSION}\"/version = \"${VERSION}\"/" pyproject.toml
else
    sed -i "s/^version = \"${CURRENT_VERSION}\"/version = \"${VERSION}\"/" pyproject.toml
fi

# Verifizieren
grep -q "version = \"${VERSION}\"" pyproject.toml || err "pyproject.toml Update fehlgeschlagen"
ok "pyproject.toml → version = \"${VERSION}\""

# src/edgesync/__init__.py
if grep -q '__version__' src/edgesync/__init__.py; then
    if [[ "$(uname)" == "Darwin" ]]; then
        sed -i '' "s/__version__ = \".*\"/__version__ = \"${VERSION}\"/" src/edgesync/__init__.py
    else
        sed -i "s/__version__ = \".*\"/__version__ = \"${VERSION}\"/" src/edgesync/__init__.py
    fi
else
    # __version__ noch nicht vorhanden → ans Ende anhängen
    echo "" >> src/edgesync/__init__.py
    echo "__version__ = \"${VERSION}\"" >> src/edgesync/__init__.py
fi
ok "__init__.py → __version__ = \"${VERSION}\""

# CHANGELOG.md: [Unreleased] → [VERSION] - DATUM
TODAY=$(date +%Y-%m-%d)

if [[ "$(uname)" == "Darwin" ]]; then
    sed -i '' "s/## \[Unreleased\]/## [Unreleased]\n\n## [${VERSION}] - ${TODAY}/" CHANGELOG.md
else
    sed -i "s/## \[Unreleased\]/## [Unreleased]\n\n## [${VERSION}] - ${TODAY}/" CHANGELOG.md
fi

ok "CHANGELOG.md → [${VERSION}] - ${TODAY} hinzugefügt"

# ── Git Commit + Tag ──────────────────────────────────────────────────────────
echo ""
git add pyproject.toml src/edgesync/__init__.py CHANGELOG.md
git commit -m "chore: bump version to ${VERSION}"
ok "git commit: chore: bump version to ${VERSION}"

git tag "v${VERSION}"
ok "git tag: v${VERSION}"

# ── Abschluss ─────────────────────────────────────────────────────────────────
echo ""
echo "=== Fertig! ==="
echo ""
echo "Nächste Schritte (in dieser Reihenfolge):"
echo ""
echo "  1. develop pushen:"
echo "     git push origin develop"
echo ""
echo "  2. main aktualisieren:"
echo "     git checkout main && git merge develop && git push origin main"
echo ""
echo "  3. Tag pushen → löst Release-Workflow aus:"
echo "     git push origin v${VERSION}"
echo ""
echo "  Danach prüfen:"
echo "  → https://github.com/DEIN_USER/edgesync/actions"
echo "  → https://pypi.org/project/edgesync/${VERSION}/"
echo ""