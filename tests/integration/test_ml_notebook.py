"""Execute notebook cells with synthetic data; never report this as ML accuracy."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib.pyplot as plt
import nbformat
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[2]


class NotebookSmokeTest(unittest.TestCase):
    def test_all_cells_train_evaluate_export_and_reload(self):
        notebook = nbformat.read(ROOT / "notebooks/domain_classifier_experiments.ipynb", as_version=4)
        nbformat.validate(notebook)
        taxonomy = json.loads((ROOT / "data/domains/taxonomy.json").read_text(encoding="utf-8"))
        categories = sorted(set(taxonomy["categories"]) - {"unknown"})
        frame = pd.DataFrame([
            {"domain": f"{prefix}{category.replace('_', '-')}-{index}.example",
             "registered_domain": f"{category.replace('_', '-')}-{index}.example",
             "category": category, "lookup_eligible": "true", "label_status": "source_mapped"}
            for category in categories for index in range(40) for prefix in ("", "sub.")
        ])
        previous = Path.cwd()
        torch.set_num_threads(2)
        try:
            os.chdir(ROOT)
            with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()):
                directory = Path(directory)
                data = directory / "synthetic-test-only.csv"
                frame.to_csv(data, index=False)
                namespace = {"__name__": "__main__"}
                for cell in notebook.cells:
                    if cell.cell_type != "code":
                        continue
                    exec(compile(cell.source, f"notebook:{cell.id}", "exec"), namespace)
                    if "parameters" in cell.metadata.get("tags", []):
                        namespace.update(DATA_PATH=data, EPOCHS=1, TRAIN_CAP_PER_CLASS=4,
                                         BATCH_SIZE=128, OUTPUT_ROOT=directory / "runs",
                                         RUN_FINAL_TEST=True, DEVICE=torch.device("cpu"))
                        for experiment in namespace["EXPERIMENTS"]:
                            experiment.update(embedding_dim=4, channels=4)
                    plt.close("all")
                self.assertEqual(len(namespace["results"]), 3)
                self.assertIsNotNone(namespace["test_metrics"])
                run = namespace["run_dir"]
                self.assertTrue((run / "selected/weights.pt").exists())
                self.assertTrue((run / "test_report.json").exists())
                self.assertEqual(len(pd.read_csv(run / "comparison.csv")), 3)
        finally:
            os.chdir(previous)
            plt.close("all")


if __name__ == "__main__":
    unittest.main()
