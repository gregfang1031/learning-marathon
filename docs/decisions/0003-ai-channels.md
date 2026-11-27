# 3. Send AI work through channels: headless Claude Code and provider APIs

Status: Accepted, 2026-11-26

## Context

Almost every feature sends work to an AI model: the interview, building the plan, fact checks and
summaries of past tasks. The app is open source and non-commercial and runs no service of its own,
so each user brings their own access to a model. Results must come back as data the app can save,
and fact checks need web search.

Options considered:

- **Headless Claude Code:** the app runs `claude -p` with JSON output and a JSON schema, under the
  user's own Claude Code sign-in. Works with a Claude subscription; Claude Code must be installed.
- **Anthropic API** through the official `anthropic` SDK, with the user's own API key. Paid per use;
  structured output, streaming and web search are built in.
- **Claude Agent SDK:** Claude Code as a Python library. Built for multi-step agents, and products
  built on it are expected to use API keys.
- **A local model** through Ollama. Free and private, but needs a strong computer, is weaker at
  long planning, and has no web search.
- **Other providers** such as OpenAI through their own SDKs, or a router library such as LiteLLM
  that reaches many providers through one function.

Also considered: calling one provider directly, one provider behind a small interface, or several
providers behind that interface.

## Decision

AI work goes through a small interface with three channels: headless Claude Code, the Anthropic API
through `anthropic`, and OpenAI-compatible APIs through the `openai` SDK with a configurable base
URL. Headless Claude Code lets anyone with a Claude subscription use the app; anyone without one
uses an API key.

## Consequences

- Each channel is its own class behind the interface and lands with its own tests. Another provider
  means another class.
- The user installs Claude Code and signs in to it; the app never handles Claude credentials and
  does not bundle Claude Code.
- What the user enters is sent to the provider behind the channel they choose.
- Web search, structured output and model names differ by channel, so each channel handles them
  itself, and a feature that needs web search may not be available on every channel.
- Tests never call a pay-per-use API. Tests that call headless Claude Code skip when it is not
  signed in, as in CI.
