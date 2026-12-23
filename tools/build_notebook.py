"""Convert a `# %%`-style Python script into a Jupyter notebook and execute it.

Usage: python tools/build_notebook.py <script.py> <output.ipynb>

Cells start with `# %%` (code) or `# %% [markdown]` (markdown). In markdown
cells every line starts with `# `, which is stripped.
"""
import sys
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor


def parse_cells(text):
    cells, kind, buf = [], None, []

    def flush():
        if kind is None:
            return
        body = "\n".join(buf).strip("\n")
        if not body.strip():
            return
        if kind == "md":
            lines = [l[2:] if l.startswith("# ") else l.lstrip("#") for l in body.splitlines()]
            cells.append(nbformat.v4.new_markdown_cell("\n".join(lines)))
        else:
            cells.append(nbformat.v4.new_code_cell(body))

    for line in text.splitlines():
        if line.startswith("# %%"):
            flush()
            kind = "md" if "[markdown]" in line else "code"
            buf = []
        else:
            buf.append(line)
    flush()
    return cells


def main(src, dst):
    src, dst = Path(src), Path(dst)
    nb = nbformat.v4.new_notebook()
    nb.cells = parse_cells(src.read_text(encoding="utf-8"))
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    ExecutePreprocessor(timeout=900, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(dst.parent)}})
    nbformat.write(nb, dst)
    print(f"executed -> {dst}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
