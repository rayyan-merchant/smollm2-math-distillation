#!/usr/bin/env bash
# Declare which lead this checkout (and its coding agent) acts as. Stored in .lead (git-ignored).
# Usage: scripts/coord/set_lead.sh rayyan|riya|rija
set -euo pipefail
cd "$(dirname "$0")/../.."
case "${1:-}" in
  rayyan|riya|rija) ;;
  *) echo "usage: $0 rayyan|riya|rija" >&2; exit 2 ;;
esac
echo "$1" > .lead
grep -qx '.lead' .gitignore 2>/dev/null || echo '.lead' >> .gitignore
# install the pre-commit ownership hook
mkdir -p .git/hooks
cat > .git/hooks/pre-commit <<'HOOK'
#!/usr/bin/env bash
python3 scripts/coord/check_ownership.py --staged
HOOK
chmod +x .git/hooks/pre-commit
echo "Lead set to '$1'. Pre-commit ownership hook installed."
echo "Next: python3 scripts/coord/status.py --owe   and   python3 scripts/coord/check_ready.py --all"
