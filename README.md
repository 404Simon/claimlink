# ClaimLink

Track scientific claims in Python and use their values in LaTeX without copying numbers by hand.

```python
from claimlink import claim

papers = load_papers()

claim(
    "number of analyzed papers",
    len(papers),
    unit="papers",
    description="Total number of papers included in the analysis.",
)
```

Every call records the value, optionally unit and description, the caller's source location and a timestamp in `claim-lock.json` in the project root (the current directory, or `CLAIMLINK_ROOT` when set). Re-running a changed value updates the file and emits a warning.

## Install

TODO

## Export to LaTeX

```bash
claimlink export
claimlink export --input claim-lock.json --output ../Paper
```

`--output` is the destination directory. ClaimLink writes `claimlink/claims.tex`, `claimlink/figures/` and `claimlink/tables/` there. The default destination is the current directory.

`claims.tex` is overwritten on every export and defines one `\csname` block per claim plus a small runtime:

```latex
% key: number-of-analyzed-papers
\expandafter\def\csname clname@number-of-analyzed-papers\endcsname{number of analyzed papers}
\expandafter\def\csname clv@number-of-analyzed-papers\endcsname{124}
\expandafter\def\csname clunit@number-of-analyzed-papers\endcsname{papers}
\expandafter\def\csname cldesc@number-of-analyzed-papers\endcsname{Total number of papers included in the analysis.}
```

Use it in the paper:

```latex
\input{claimlink/claims.tex}

The analysis includes \clv{number-of-analyzed-papers} papers.
```

Commit `claim-lock.json` and treat `claimlink/` as generated.

If your publisher requires a flattened folder structure and no macros or inputs in the `paper.tex`, [`docs/submission-buildstep/`](docs/submission-buildstep/README.md) shows a `latexmkrc` that adds a buildstep providing exactly that.

## Figures and tables

Pass figure or table objects to `artifact()`. ClaimLink saves it next to the lock and records its path, description, source location, hash and size.

```python
from claimlink import artifact

fig, ax = plt.subplots()
ax.plot(epochs, loss)
artifact("training loss", fig, bbox_inches="tight")
# artifacts/training-loss.pdf

artifact("main results", df, index=False, float_format="%.2f")
# artifacts/main-results.tex
```

Supported payloads are objects with `savefig`, `write_image`, `to_latex` or `save` and raw LaTeX strings. `description` is ClaimLink metadata. All other keywords are forwarded to the saver, except `format`, which selects the filename suffix.

Use the tracked files in LaTeX:

```latex
\begin{figure}
  \centering
  \clfig[width=\linewidth]{training-loss}
  \caption{Training and validation loss.}
\end{figure}

\begin{table}
  \centering
  \cltab{main-results}
  \caption{Main benchmark results.}
\end{table}
```

If your publisher does not accept `\input` or custom macros, [`docs/single-file-submission/`](docs/single-file-submission/single-file-submission.md) shows a `latexmkrc` that builds the PDF from a generated single-file copy while the source keeps the claim commands.

## Claim keys and commands

Keys get derived from the claim name. Names that map to the same key abort the export.

| Command                                        | Effect                                                                |
| ---------------------------------------------- | --------------------------------------------------------------------- |
| `\clv{key}`, `\clunit{key}`, `\cldesc{key}`    | Print the value, unit, or description and record the use.             |
| `\clv*{key}`, `\clunit*{key}`, `\cldesc*{key}` | Print only: no record, anchor, or usage row. For titles and captions. |
| `\clcite{key}`                                 | Print nothing and record a `cite` use.                                |
| `\clvalue{key}`                                | Expandable integer/plain-decimal accessor that records nothing.       |

`\clvalue` is an expandable accessor for integer and plain-decimal claims. It records no usage, so pair it with `\clcite` when the occurrence should be tracked:

```latex
\clcite{retained-findings}\num{\clvalue{retained-findings}}
```

## Claims table and usage (join) table

```latex
\cltable   % tabular, inside a float
\cltable*  % longtable, spans pages, outside floats
\clusage   % usage table built from the previous pass
\clusage*  % longtable usage table
```

## Join table across documents

Each compile writes `<jobname>.clmdata` in the LaTeX build directory. You can print multiple usage tables from those files with no extra CLI step (e.g. to print usage tables for both the main paper as well as the supplement in the supplement):

```latex
\usepackage{longtable}  % required by both commands

\claimlinkusagefile{main}  % rows written by main.tex
\claimlinkusageself        % rows written by this document
```

## Notebooks with nbconvert

JupyterLab works with no extra setup, a plain `jupyter nbconvert --execute` however does not tell the kernel which notebook or cell it is running.
To get these fields, please use our bundled preprocessor instead of `--execute`:

```bash
pip install "claimlink[nbconvert]"

jupyter nbconvert --to notebook \
  --Exporter.preprocessors=claimlink.nbconvert.ClaimLinkPreprocessor \
  paper.ipynb
```
