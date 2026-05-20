"""
Export Lookup Table in report-ready format (Section 6.3 style)
"""

from pathlib import Path
from BTP_transfer_mac.lookup_table import EnergyQualityLookupTable
from BTP_transfer_mac.populate_lookup_table import create_demo_lookup_table


def export_markdown_table():
    """Export as Markdown table for report."""
    if not Path("lookup_table.csv").exists():
        create_demo_lookup_table()
    lt = EnergyQualityLookupTable("lookup_table.csv")
    df = lt.get_dataframe().dropna(subset=["energy_j_per_token", "accuracy_pct"])
    df = df.sort_values(["task_type", "model", "prompt_level"])

    lines = [
        "## Energy-Quality Lookup Table (Sample)",
        "",
        "| Task | Model | Prompt Level | Energy (J/token) | Accuracy (%) |",
        "|------|-------|--------------|------------------|--------------|",
    ]
    for _, row in df.iterrows():
        lines.append(
            f"| {row['task_type']} | {row['model']} | {row['prompt_level_name']} | "
            f"{row['energy_j_per_token']:.5f} | {row['accuracy_pct']:.0f} |"
        )
    out = "\n".join(lines)
    with open("lookup_table_report.md", "w") as f:
        f.write(out)
    print("Exported lookup_table_report.md")
    print(out[:800] + "..." if len(out) > 800 else out)


if __name__ == "__main__":
    export_markdown_table()
