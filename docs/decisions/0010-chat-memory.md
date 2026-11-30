# 10. Each chat reply is written from the database, a summary and the latest exchanges

Status: Accepted, 2026-11-29.

## Context

The chat beside the plan answers questions about the plan and the learner's own work. A model
remembers nothing between calls, so each call has to be sent what it should know. Sending the
whole chat history dilutes the model's attention as a chat grows, and makes every message cost
more than the one before.

Options considered:

- **The whole history:** simple, but cost and dilution grow with every message.
- **The database plus the latest exchanges:** older messages drop out of what the AI sees.
- **The database, a summary and the latest exchanges:** an extra call now and then folds the
  oldest exchanges into a summary, so nothing drops out.

## Decision

Each reply is sent the learner, their plan and progress, their module feedback and the part of
the plan the message is about, all built fresh from the database, plus the chat's summary and
its exchanges not in the summary yet, word for word. Once `keep` exchanges pile up, a separate
call folds the oldest `fold` of them into the summary; both are set in Global settings
(10 and 5 by default, with keep ≥ fold ≥ 5).

## Consequences

- A reply always reflects the plan as it is now, such as a track ticked a minute ago.
- What any one message costs stays bounded, however long the chat runs.
- Older exchanges reach the AI only as the summary, which is the AI's own words about them.
- A failed summary loses nothing: the exchanges stay word for word until a later fold works.
- The Memory view in the chat shows the learner exactly what the next message is sent with.
