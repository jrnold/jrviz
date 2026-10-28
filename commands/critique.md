---
description: Critique a figure (image, sidecar JSON or directory) against the
  jrviz style rules
argument-hint: <figure.png | figure.json | dir>
---

Use the `figure-critic` agent to review: $ARGUMENTS

If no path is given, use the figure most recently written in this conversation.
If there is none, ask for one.

Relay the agent's findings to the user, P0 to P3, each with its rule ID,
evidence and suggested fix, plus the inconclusive and overridden lists. Do not
apply any fixes unless the user asks.
