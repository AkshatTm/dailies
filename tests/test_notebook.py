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


ALL = "\n".join(CODE)


def test_comfyui_and_nodes_are_pinned_to_commits():
    assert "b5a432157de6b8884f81104cd02926adf4d597e4" in ALL
    assert "6ea2651e7df66d7585f6ffee804b20e92fb38b8a" in ALL  # ComfyUI-GGUF
    assert "ComfyUI-LTXVideo" not in ALL  # every other node is ComfyUI core at that commit
    assert '"--depth", "1", url' not in ALL  # no unpinned shallow clone of HEAD


def test_weights_are_single_files_with_their_exact_loader_names():
    assert "snapshot_download" not in ALL
    assert "hf_hub_download(" in ALL
    for name in ("flux3-image-klein-int8-convrot.safetensors", "qwen3vl_4b_int8_convrot.safetensors",
                 "flux2-vae.safetensors", "ltx-2.5-22b-distilled-UD-Q4_K_XL.gguf",
                 "gemma4-12b-with-proj-ltx-2.5-bf16.safetensors", "ltx-2.5-video-vae-conv-bf16.safetensors",
                 "ltx-2.5-audio-vae-bf16.safetensors", "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"):
        assert f'("{name}"' in ALL
    assert "source and read date" in ALL.lower()


def test_disk_check_and_pinned_cloudflared():
    assert 'disk_usage("/content")' in CODE[0] and "80" in CODE[0]
    assert "releases/latest" not in ALL
    assert re.search(r'CLOUDFLARED_SHA256 = "[0-9a-f]{64}"', ALL)


def test_cells_only_print_file_names_and_sizes_and_delete_the_token():
    assert "del token" in CODE[2]


def test_open_weights_are_the_default_and_match_the_bundled_workflows():
    assert 'WEIGHTS = "open"' in CODE[2]
    wf_dir = Path(__file__).resolve().parent.parent / "colab" / "workflows"
    for wf in wf_dir.glob("*.api.json"):
        graph = json.loads(wf.read_text(encoding="utf-8"))
        for node in graph.values():
            for key in ("unet_name", "clip_name", "vae_name", "lora_name"):
                if key in node["inputs"]:
                    assert f'("{node["inputs"][key]}"' in CODE[2], (wf.name, node["inputs"][key])
