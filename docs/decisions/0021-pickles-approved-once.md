# 0021 — Pickles: each file approved once, and what it holds listed

**Status:** accepted (2026-12-07)

## Problem

Authors often share results as pickles (`.pkl` files), such as a table of
fitted values saved by pandas. Opening a pickle can run code saved in it,
so the derive step flags every script that opens one, and each flagged
script waits for the user to read it. In one audit, most of a step's
scripts read the same few pickles, and all of them waited.

Two more costs follow from not opening pickles:

- **The materials list says nothing about them.** `work/materials/files.md`
  ([0014](0014-list-the-materials.md)) gives a table's first row, a MATLAB
  file's variables, and a JSON file's keys, but no contents for a pickle.
- **Assistants guess.** An assistant may not open a pickle while it
  explores, so it works out the columns from the authors' code, and its
  script fails or reads the wrong column when the guess is wrong.

The flag looks at the wrong thing. The risk is in the file, not in the
script: once the user trusts a pickle, every script that opens it carries
the same risk, and reading each script again adds nothing.

## Decision

1. **The user approves each pickle once.** When the materials hold
   pickles that are not yet approved, the guide lists them (path and size)
   before the derive step and asks whether the tool may open them. Each
   approved file is saved in the manifest with its checksum:

   ```yaml
   settings:
     pickles:                    # pickles the tool and scripts may open
       - path: code/results/fits.pkl
         sha256: 0123abc...
   ```

   An approval holds only while the file's checksum matches, so a file
   replaced by new materials is asked about again.

2. **The tool lists what each approved pickle holds.** It opens each one
   in a separate Python process and writes its structure to
   `work/materials/files.md`, as for other data files: its type; for a
   table, its shape, columns with their types, and index; for a
   dictionary, its keys and the type of each value; for an array, its
   shape and type. A pickle that names classes from the authors' code is
   opened with the code folder on Python's path, which runs that code
   when it loads; the guide's question says so. A pickle that cannot be
   opened is listed with the reason, such as a module that is not there.

3. **Scripts that open only approved pickles are not flagged for it.**
   The script check works out the path of each pickle a script opens. A
   path that matches an approved file is not flagged; a path that matches
   none, or one the check cannot work out, is flagged as now. The check
   still flags everything else it looks for.

4. **Assistants' permissions do not change.** They still may not open
   pickles while exploring; they read the structure from `files.md`.

## Why

One review per file, at the point where the risk is, replaces one review
per script. Values still come from the authors' own files, as received
([0001](0001-workspaces.md)), and the listing gives every assistant the
same view of what the files hold, without opening them.

## Not done

- **A converted copy.** Saving each pickle once as a file that cannot run
  code (parquet or CSV), for scripts to read instead, was considered and
  not adopted. A CSV loses column types and the index; parquet cannot hold
  nested objects or classes from the authors' code; and values would come
  from the tool's conversion rather than the authors' file. Parquet would
  also add a package.
- **A restricted loader** that refuses all but known pandas and numpy
  classes. Which internal functions a pandas pickle calls changes between
  versions, so the list would break, and pickles of the authors' own
  classes would still need their code.
- **Letting assistants open pickles.** An assistant exploring on its own
  would open files no one has approved.
