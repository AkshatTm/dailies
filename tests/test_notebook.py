import ast
import json
import re
from pathlib import Path

NB = json.loads((Path(__file__).resolve().parent.parent / "colab/dailies_comfy.ipynb").read_text(encoding="utf-8"))
CODE = ["".join(c["source"]) for c in NB["cells"] if c["cell_type"] == "code"]


def test_five_code_cells_and_untested_header():
    assert len(CODE) == 5
    assert NB["cells"][0]["cell_type"] == "markdown"
    assert "Untested in v0.1" in "".join(NB["cells"][0]["source"])


def test_outputs_cleared():
    for c in NB["cells"]:
        if c["cell_type"] == "code":
            assert c["outputs"] == [] and c["execution_count"] is None


def test_cells_are_valid_python():
    for src in CODE:
        ast.parse(src)


def test_token_read_from_colab_secret_and_never_printed():
    all_code = "\n".join(CODE)
    assert 'userdata.get("HF_TOKEN")' in all_code
    assert not re.search(r"print\([^)]*\btoken\b", all_code)
    assert not re.search(r"hf_[A-Za-z0-9]{10,}", json.dumps(NB))


def test_last_cell_prints_url_line():
    assert 'print(f"COMFY_URL={tunnel_url()}")' in CODE[-1]
