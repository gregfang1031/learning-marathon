# 13. The module writer may open the pages its searches find

Status: Accepted, 2026-12-04. Changes ADR-0006, where only checks open pages, for module writes.

## Context

A module writer with web search only sees search results: titles, links and short excerpts. Its
knowledge and steps come from the model's general knowledge, and only the checker ever reads the
sources. Learners read the knowledge and steps as short guidelines and do most of their study in
the links. The goal is for a track's own text to carry at least as much of the teaching as its
links, which needs the writer to see what its sources teach.

Options considered:

- **The writer opens pages with its channel's own tool**, in the same call. On headless Claude
  Code that tool returns a summary of the page written by a helper model.
- The app's own reader downloads the chosen sources in full and a second writer call writes from
  that text. Recorded in the decisions table as the next step, not built yet.
- Web search only, as before.

## Decision

Module writes may open pages as well as search. A link is still kept only if a search in that
call returned it; a page reached only by opening another one is never cited. The writer's
knowledge is no longer held to two to five sentences: it may run to a few paragraphs, until it
covers what the sitting needs. Each step says what to do and how, what it looks like when it's
right and what to do if it isn't, in up to a few sentences. The fixed examples of knowledge and
steps are gone from the writer's instructions, so their length isn't copied. New rules ask for
current facts with one named version, agreement with the linked sources, no guesses stated as
facts, the writer's own words, and a last read-through so no track contradicts an earlier one.

## Consequences

- Writing a module takes longer when the writer opens pages: in a test on 27 Nov, opening pages
  took module 1 from 82 s to 154 s on Opus.
- More page text enters a writing call, so the fences and ground rules of ADR-0005 apply to it
  as they do to checks.
- Longer knowledge gives the checker more to confirm with one finding per track, so more tracks
  may come back Unverified.
- On module 1 of the two showcase marathons, knowledge grew from 63 and 77 words a track to 148
  and 254, and step text from about 125 to about 310 words a track. In those runs the writer
  opened no pages, as opening them is allowed, not required, and one conflict between tracks
  remained despite the read-through rule.
- The OpenAI-compatible channel writes with the app's own page tool, as its checks already do.
