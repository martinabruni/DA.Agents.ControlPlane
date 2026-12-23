#!/usr/bin/env sh

npx skills add https://github.com/github/awesome-copilot --skill microsoft-docs

# Matt Pocock
npx skills add mattpocock/skills --skill triage --skill setup-matt-pocock-skills --skill to-prd --skill codebase-design --skill diagnosing-bugs --skill domain-modeling --skill grill-me --skill grill-with-docs --skill grilling --skill implement --skill improve-codebase-architecture --skill qa --skill research --skill tdd --skill teach --skill to-spec --skill to-tickets --global --agent codex --agent github-copilot --agent opencode --agent claude-code --yes

# Anthropic
npx skills add anthropics/skills --skill skill-creator --global --agent codex --agent github-copilot --agent opencode --agent claude-code --yes

# Firecrawl
npx skills add firecrawl/anydoc --skill convert-documents-to-markdown --global --agent codex --agent github-copilot --agent opencode --agent claude-code --yes
