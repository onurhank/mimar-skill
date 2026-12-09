# Mimar v2.0 — Smart macOS Web SOTA Orchestrator Skill

Routes heavy coding, architectural planning, and SOTA code reviews from local agents (Claude Code, Antigravity, Codex, Cursor) to your open macOS Google Chrome **Google AI Studio (Gemini 4 Carbon)**, **Gemini Web (Deep Think)**, or **ChatGPT Plus** tabs — burning **zero weekly local agent tokens**.

## What's New in v2.0
- **Auto-Session & SHA256 Delta Sync:** Automatically reuses your open SOTA tab within the same project without re-uploading the whole repo, sends only locally modified files (`Delta Sync`) so patches never drift, and auto-rotates after 6 turns or ~250K tokens to prevent context rot.
- **4 Isolated Tab Roles:** `MIMAR-DEEP` (default AI Studio), `MIMAR-FAST` (`--fast`), `MIMAR-GEMINI` (`-g`), `MIMAR-GPT` (`-c`) — never touches your personal chat tabs.
- **Armored Patcher & Instant Rollback:** Blocks ambiguous multi-location matches, verifies Python syntax via `py_compile`, and backs up touched files (`mimar --undo`).
- **Read-Only Audit & Blueprint Modes:** `--review` (`AI_REVIEW.md`) and `--plan` (`AI_PLAN.md`).

## Prerequisites (macOS + Google Chrome)
1. Node.js installed (for `repomix`).
2. In Google Chrome: **View > Developer > Allow JavaScript from Apple Events**
3. Grant macOS **Accessibility / Automation** permission when prompted.

## Installation

    npx skills add onurhank/mimar-skill -g

## CLI & Agent Usage
- **Claude Code:** `/mimar refactor the pipeline and add tests`
- **Antigravity / Codex:** `mimar: review this module for statistical edge cases`
- **Direct CLI:** `mimar --review "check memory leaks"`, `mimar -c "second opinion on bug"`, `mimar --undo`, `mimar --status`
