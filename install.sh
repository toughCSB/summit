#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGENTS_TARGET="${HOME}/.agents/skills/summit"
CLAUDE_SKILLS_DIR="${HOME}/.claude/skills"
CLAUDE_TARGET="${CLAUDE_SKILLS_DIR}/summit"

mkdir -p "${AGENTS_TARGET}/references" "${AGENTS_TARGET}/scripts" "${CLAUDE_SKILLS_DIR}"

cp "${SRC_DIR}/SKILL.md" "${AGENTS_TARGET}/SKILL.md"
cp "${SRC_DIR}/references/"*.md "${AGENTS_TARGET}/references/"
cp "${SRC_DIR}/scripts/"*.py "${AGENTS_TARGET}/scripts/"
chmod +x "${AGENTS_TARGET}/scripts/summit_ctl.py" "${AGENTS_TARGET}/scripts/test_summit_ctl.py"

rm -rf "${CLAUDE_TARGET}"
ln -s "../../.agents/skills/summit" "${CLAUDE_TARGET}"

if [ -d "${HOME}/.grok/skills" ]; then
  rm -rf "${HOME}/.grok/skills/summit"
  ln -s "../../.agents/skills/summit" "${HOME}/.grok/skills/summit"
fi

python3 -B -m unittest discover -s "${AGENTS_TARGET}/scripts" -p "test_*.py" -v

echo ""
echo "Summit skill installed:"
echo "  - Shared hub (AGY / Codex / OMO): ${AGENTS_TARGET}"
echo "  - Claude Code / Grok symlink:     ${CLAUDE_TARGET} -> ../../.agents/skills/summit"
