---
name: self-review
description: Self-review the current implementation for one Issue before external review.
argument-hint: "[issue-number]"
disable-model-invocation: true
context: fork
agent: general-purpose
background: false
disallowed-tools: Write Edit NotebookEdit
---

Review the branch diff against main for Issue $0. Read only. Do not edit, commit, push or change GitHub state.
Apply AGENTS.md to the acceptance criteria, contracts, regressions, boundaries and test coverage.
Report the head, evidence, gaps and blocking vs non-blocking findings.
If clear, conclude “self-review: blockingなし”. This does not establish CI success, independent review, merge authorization or Issue completion.
