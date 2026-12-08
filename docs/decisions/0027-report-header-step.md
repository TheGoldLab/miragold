# 0027 — The report's header is drafted by an assistant and written by the tool

**Status:** accepted (2026-12-08). Recorded after it was built.

## Problem

The report opens with the audit's own header, `report/header.html`: the
paper, what the audit covers, and where each material came from. Writing
it by hand repeats what the manifest and the paper's first page already
say, and an assistant asked for HTML could put anything in the page.

## Decision

1. **A step of its own, `header`, after crosscheck.** The assistant gets
   the manifest and the paper's first page and answers with the header's
   parts as plain text: a short heading, the title word for word, where
   it was published, what the audit covers, and a line for each material.
2. **The tool checks the parts and writes the HTML.** The title must be
   on the first page word for word, and the manuscript and the code (if
   the manifest names any) must each have a line.
3. **The file, once there, is the user's.** The step is not handed off
   again once `report/header.html` exists, whoever wrote it; the user
   edits that file to change it.

## Why

Plain text the tool turns into HTML keeps markup out of the reply; the
title check catches a header written for the wrong paper or version.
