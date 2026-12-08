# 0028 — Code shared on OSF, pinned by a list of checksums

**Status:** accepted (2026-12-08). Recorded after it was built.

## Problem

The tool pins the authors' code to the commit the paper used. Some
authors share their code on OSF (osf.io) instead of a git host, and OSF
has no commits.

## Decision

1. **The manifest names the OSF project as the code's repository**, with
   no commit, and the guide offers the download (`miragold osf`).
2. **A list pins what was fetched.** `osf_files.json`, written beside the
   files, gives each file's path, size, SHA-256, OSF version, and date,
   and names the files left out. Every download is checked against the
   SHA-256 that OSF gives.
3. **Large files are left out by default.** Files over 10 MB (usually
   data) are fetched only if asked for.
4. **Only the project's own OSF storage is read**, not its sub-projects
   or linked storage such as Dropbox.

## Why

Checksums do for OSF what a commit does for git: they say exactly which
files the audit read, so another auditor can tell whether the files
changed since. Data can be large, and is often fetched separately.
