# 0020 — AI use kept small: instructions sent once, read only what is needed

**Status:** accepted (2026-12-07)

## Problem

An audit sends many tasks to an assistant ([0011](0011-guided-audit.md)),
and what each task costs is mostly text the assistant reads, not text it
writes. Three habits made that cost much larger than it needs to be:

- **Every task carries its step's full instructions.** For a trace task
  that is about three quarters of the file. An assistant that works
  through ten tasks reads the same instructions ten times. A coding
  assistant also keeps every copy in its conversation, and reads the
  whole conversation again on each later turn.
- **Nothing says how to read the shared files.** A coding assistant gets
  the Methods, a map of the code, and the code itself as files. These run
  to tens of thousands of words, and an assistant left to itself reads
  them whole, again in each task. In one audit, assistants working in
  parallel this way used their whole usage allowance before the trace step
  was half done.
- **API mode pays full price for repeated text.** Each task resends its
  step's instructions (and, in trace, the whole Methods), and a reply sent
  back for correction resends the whole conversation. The API can cache a
  repeated opening and charge about a tenth of the usual rate for it, but
  the tool did not ask it to.

A coding assistant can also split a step among several helpers working at
once. The tool told it to run `miragold audit` after each reply, which
rewrites the task files while the others are still reading them.

## Decision

**Instructions once, for an assistant that reads files.** In files mode
each step's instructions are written once, to `work/<step>/instructions.md`,
and each task file holds only its own material and a line pointing there.
Only the parts that apply are written: for trace, the code is always a
folder, so the parts about a link, an index, and asking for code are left
out. A task pasted into a chat, or sent through the API, still carries its
instructions, since the assistant has nothing else to read.

**How to read, said in the instructions.** For a coding assistant, the
trace instructions say to start from the files each task names; to read
only the entries of the code map and the Methods paragraphs it needs;
to read code by searching and by line ranges, never whole files; and to
write and check each reply as soon as it is done.

**A run that suits helpers working at once.** What the guide tells a
coding assistant gives the command that checks one reply
(`miragold import <step> <reply> --handoff <task>`), says not to run
`miragold audit` while helpers are working, and suggests giving each
helper the tasks about one figure, with a few at a time.

**API mode caches what tasks share.** The instructions, and the material
every task of a step shares (trace's Methods), come first in each task,
and the tool asks the API to cache them. A later task, or a correction,
reads them from the cache.

**A principle.** [Development](../development.md) already says a handoff
carries only what its assistant needs. It now also says that an assistant
is told what it may skip and how to read what it is given.

## Why

The cost of an audit should go to judgment about the paper, not to
reading the same text again. None of this changes what an assistant is
asked to find or how its reply is checked, so answers stay comparable
across modes and across audits.

## Not done

- **Smaller models for some steps.** Which model an assistant uses is the
  user's choice, and the tool cannot tell how a smaller one would do on a
  given step. The guide may suggest one later, once audits show where a
  smaller model is good enough.
- **The API's batch discount.** Batched requests cost half as much, but
  can take up to a day and do not suit a guided run that checks each
  reply as it comes back.

## Notes

- 2026-12-13: **Each item once per task.** In one audit, compare tasks
  ran to 60 KB: the same Methods sentence or recomputed value was listed
  again, under a new label, for every facet and claim it bore on, and
  every manuscript item spelled out its section's full title. An item now
  keeps one label through a compare task and is shown in full once; later
  listings point back to it. Manuscript places are paragraph labels,
  listed once. This made those tasks about a sixth smaller (compare v17).
  In derive tasks, a Methods sentence is now quoted once too; their size
  is mostly the code each claim needs, already shown once.
  The crosscheck task names each section once, over its claims, and
  quotes words shared by a claim's values once (about a third
  smaller), and its saved answer keeps the candidate groups it was given,
  so a later answer can be matched to it. In files mode, a task file over
  40 KB says to read it in parts, by line ranges (crosscheck v2).
