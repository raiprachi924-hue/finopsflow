"""Generate docs/aws_mapping.md and docs/azure_mapping.md from the MAPPING tables in the code.

Usage: python -m src.mappings.docs
"""
from pathlib import Path
from . import aws, azure

SPECS = [("AWS", "aws_mapping.md", aws, "AWS Cost and Usage Report (CUR)"),
         ("Azure", "azure_mapping.md", azure, "Azure Cost Management export (cost details)")]


def render(title, module, source_name) -> str:
    L = [f"# {title} -> FOCUS 1.0 mapping", "",
         f"Source: {source_name}. Target: the FOCUS 1.0 schema in `src/focus_schema.py`.",
         "This file is generated from the `MAPPING` table in the mapping code (`python -m src.mappings.docs`). Do not edit it by hand.", "",
         "## Column mapping", "", "| FOCUS column | Source column | Rule |", "|---|---|---|"]
    for col, (src, rule) in module.MAPPING.items():
        L.append(f"| `{col}` | {src} | {rule} |")
    L += ["", "## Provider-specific cost fields", "", module.COST_NOTES, "## Assumptions to confirm with the team or the FOCUS spec", "", module.ASSUMPTIONS]
    return "\n".join(L)


if __name__ == "__main__":
    out = Path("docs"); out.mkdir(exist_ok=True)
    for title, fname, module, source in SPECS:
        (out / fname).write_text(render(title, module, source), encoding="utf-8")
        print(f"wrote docs/{fname}")
