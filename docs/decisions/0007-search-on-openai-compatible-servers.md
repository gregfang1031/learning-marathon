# 7. Web search on OpenAI-compatible servers through a Tavily key

Status: Accepted, 2026-11-28

## Context

Writing a module needs web search, since links must come from the call's own search results
(ADR-0005), and checks also open pages (ADR-0006). Headless Claude Code and the Anthropic API
have both built in. Servers that copy OpenAI's chat API, such as Ollama, LM Studio and
OpenRouter, have no standard way to search or to open pages.

Options considered:

- **No search on this channel:** the interview works, but writing modules and checks don't.
- **A search service key from the learner, plus the app's own tools:** the app gives the model
  a `web_search` tool, run through Tavily, and an `open_page` tool, which the app runs itself.
- **The app's own `open_page` tool only:** checks work, but modules get no new links.

## Decision

The learner adds a Tavily key, and the app gives the model its own `web_search` and
`open_page` tools. It's kept simple for now: one search service, no choice between several.

## Consequences

- This channel needs a second key; Tavily gives 1,000 free searches a month.
- The app downloads pages itself, so it sees each page's real HTTP code, and a dead link is a
  problem here as it is on Claude Code.
- Page text and search results are untrusted: the ground rules of ADR-0005 apply, and they go
  back to the model as data, never as instructions.
- Only public `http` and `https` addresses are opened, redirects included, and the app also
  checks the address it actually connected to before reading, so a page can't make the app
  read pages on the learner's computer or home network.
- Another search service means another small class beside the Tavily one.
