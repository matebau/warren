# Gemini model selection in Warren

- **Team member** M
- **Date** 2026-12-06
- **Commit** See the Git history for this file.
- **Orchestrator** Codex (GPT-6, effort unspecified)

## What and why

Profile now saves a Paid mode switch and a default Gemini model for receipt scans and new chats. Warren Chat can override that default for the current conversation. Free mode keeps the existing chat model and automatic receipt fallback. Billing continues to follow the Google project associated with the configured API key.

## Steps

1. Implemented the compatible Gemini model catalog, chat picker, and chat request routing with three Codex subagents using inherited model settings.
2. Connected Profile settings, secure storage, and the receipt scan request.
3. Passed 21 offline tests covering the model catalog, Profile persistence, chat and receipt routing, and calendar regression coverage.

## Notes for other agents

The Gemini API key keeps its existing secure storage entry. Paid mode and the default model are stored together under `gemini_model_preferences`. Chat model overrides are held in memory and reset when a chat is opened or started.
