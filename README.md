# Mimar — Zero-Token macOS Web SOTA Orchestrator Skill

Delegates heavy multi-file coding, architecture, and debugging tasks from local agents (Claude Code, Antigravity, Codex, Cursor) directly to your open macOS Google Chrome **Google AI Studio (Gemini 4 Carbon)** or **Gemini Web (Deep Think)** tab via native AppleScript + Repomix, then applies patches locally with zero agent tokens.

## Prerequisites (macOS + Google Chrome)
1. Node.js installed (for `npx repomix`).
2. In Google Chrome menu bar, enable:
   **View > Developer > Allow JavaScript from Apple Events**
3. Grant macOS **Accessibility / Automation** permission to your terminal/IDE when prompted on first run.

## Installation (Claude Code, Antigravity, Codex, Cursor)

    npx skills add YOUR_GITHUB_USERNAME/mimar-skill -g

## Usage
- **Claude Code:** `/mimar add geometric mean and unit tests`
- **Antigravity / Codex:** `mimar: add geometric mean and unit tests`
