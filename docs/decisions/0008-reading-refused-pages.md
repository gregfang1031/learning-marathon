# 8. The app reads a refused page itself, under its own name

Status: Accepted, 2026-11-29. Changes ADR-0006 for pages the AI's reader is refused.

## Context

Checks open the pages they judge with the AI's own page reader (ADR-0006). Some sites refuse
that reader while serving the same page to other programs: Blender's official manual and
course, behind Cloudflare, refused every page Claude Code tried, so those tracks could only
ever be "unverified", and rewrites kept choosing them because the plan prefers official
sources. Those sites' robots.txt allows search, forbids AI training and says nothing about
giving pages to an AI.

Options considered:

- **Keep "unverified"** for any page the AI's reader can't open.
- **The app reads the page itself, under its own name, following robots.txt:** it skips a site
  that forbids its name or says `ai-input=no`.
- **The app reads the page itself as an ordinary program,** with no name and no robots.txt.

## Decision

When the AI's reader didn't load a track's page, the app reads it itself, naming itself
`LearningMarathon` with a link to this repository and following the site's robots.txt, and one
short extra call on the stronger model, with no tools, judges the findings still unverified
from those pages. The same name and rules apply to every page the app reads.

## Consequences

- A check may make one extra AI call, only when a finding stayed unverified, one of the
  track's pages didn't load for the AI's reader (refused, failed or never opened), and the app
  could read it.
- Only the pages the app read and showed to that call can verify what it says; a finding it
  leaves out stays as the first call left it.
- A site that says no, in robots.txt or by refusing the app too, stays "unverified".
- robots.txt is read as RFC 9309 says (groups for the same agent merged, the longest rule
  wins, redirects followed); a server error on it counts as no, and a site without one has no
  rules.
- The page text the app reads is used for that check only, fenced as untrusted (ADR-0005).
- Video pages stay "unverified": neither reader can watch a video.
