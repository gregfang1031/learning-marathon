# 6. Checks open the pages they check

Status: Accepted, 2026-11-28. Changes the "least tool access" rule of ADR-0005 for checks only.

## Context

ADR-0005 gives a call that needs the web only web search. The check pass has to confirm that a
track's knowledge matches its sources and that each link is free and usable for the learner,
which a search result alone can't show. So a check must read the pages.

Options considered:

- **The AI opens the pages itself.** Headless Claude Code has a page-fetching tool, and the
  Claude API has a web fetch tool. Other providers have no standard one, so the app gives the AI
  its own "open page" tool and downloads the page when asked.
- **The app downloads each page and hands its text to the AI**, which gets no tools.

## Decision

The AI opens the pages itself, in check calls only. Calls that write the plan keep web search
only. When a page won't open, the AI can try another way, such as another page or a
search, where an app that downloads pages itself can only report the failure.

## Consequences

- Each channel reports the pages a check opened, so the app counts a "verified" only when its
  page was really read in that call, as it does for links today.
- Page text is untrusted: the ground rules and fences of ADR-0005 apply to it.
- Headless Claude Code reads a summary of the page written by its own helper model, not the page
  itself.
- Sites that refuse automated readers come back as "unverified", never as "verified".
- A channel without a fetch tool needs the app's own page tool before it can run checks.
