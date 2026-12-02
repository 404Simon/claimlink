# Submission buildstep

Copy [`latexmkrc`](latexmkrc) into the project root. Then every `latexmk` build of the main file (including Overleaf) compiles the paper from a flattened, submission-ready copy in `build/`. The PDF you see is the PDF built from the source you submit.

Adjust `$main` at the top of the hook if your main file is not `paper.tex`; the flat copy is `build/paper.tex` and the root PDF is `<main-stem>.pdf` (`paper.pdf`).

```bash
claimlink export --input claim-lock.json --output .
latexmk -pdf paper.tex
```

The first command writes `claimlink/claims.tex`, `claimlink/figures/` and `claimlink/tables/`. Those files must be present when you build; commit the generated `claimlink/` tree if you build on Overleaf.

## What the hook produces

On every main build `build/` is wiped and recreated, so nothing stale survives. It then contains:

- the flattened `<main-stem>.tex` with `\includegraphics{<basename>}` calls
- every figure used by `\clfig`, copied flat as `<basename>`
- the class from `\documentclass` (if the `.cls` is in the project root)
- custom `.sty`, `.bst` and `.bib` files from the project root, plus the generated `<main-stem>.bbl`
- the PDF and aux files, because latexmk compiles inside `build/`

The hook copies `build/<main-stem>.pdf` to `<main-stem>.pdf` in the project root after a successful build, so Overleaf shows the PDF even though it hides `build/`. The old root PDF is removed when a main build starts, so a failed build cannot leave a stale PDF visible.

## Usage data

The ClaimLinks usage table commands (`\cltable`, `\clusage`, `\claimlinkusagefile` and `\claimlinkusageself`) need the runtime and a previous LaTeX pass. Put them into a supplement.

For a JSON record instead of printed tables, run `claimlink usage` on `<jobname>.clmdata` after the build (see the main README).

When a build includes `supplement.tex`, the hook first builds the source main in a `File::Temp` directory outside `build/` to record `claimusage.clmdata`, copies it to `<main-stem>.clmdata`, and removes the temp directory. There is no `build/usage`. The build fails if that source build, the copy, or a `\claimlinkusagefile{...}` data file referenced by the supplement is missing.

The hook touches only ClaimLink commands and `claimlink/` paths:

- `\clv`, `\clvalue` become their values; `\clunit`/`\cldesc` add the optional unit or description
- `\clcite` is removed after checking that the key exists
- `\clfig[opts]{key}` becomes `\includegraphics[opts]{<basename>}`
- `\cltab{key}` inlines the flattened table artifact
- every `\input{claimlink/claims.tex}` is removed

Unknown keys and unhandled ClaimLink commands stop the build with an error.

Because the main compiles in `build/` and the supplement in the project root, build them in separate `latexmk` invocations, one line per file in your `Makefile`.
