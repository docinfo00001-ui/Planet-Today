import json
from pathlib import Path


NOTEBOOKS = (
    Path("notebooks/Planet_Today_Free_Voice_Audition_Colab.ipynb"),
    Path("notebooks/Planet_Today_Free_Bilingual_TTS_Colab.ipynb"),
)


def test_voice_colab_notebooks_are_valid_json_and_python_cells_compile():
    for path in NOTEBOOKS:
        notebook = json.loads(path.read_text(encoding="utf-8"))
        assert notebook["nbformat"] == 4
        assert notebook["cells"]
        for index, cell in enumerate(notebook["cells"]):
            assert isinstance(cell.get("source"), list)
            if cell.get("cell_type") != "code":
                continue
            source = "".join(cell["source"])
            python_lines = [
                line for line in source.splitlines()
                if not line.lstrip().startswith(("%", "!"))
            ]
            compile("\n".join(python_lines), f"{path}:cell-{index}", "exec")


def test_voice_colab_notebooks_pin_same_engine_and_checkpoint():
    for path in NOTEBOOKS:
        notebook = json.loads(path.read_text(encoding="utf-8"))
        source = "\n".join(
            "".join(cell.get("source", []))
            for cell in notebook["cells"]
            if cell.get("cell_type") == "code"
        )
        assert "c6b376868e268551d065c4206193e96257bef4a1" in source
        assert "76aedafc325fb72413569a0e15121d58ea2ac312" in source
        assert "Maya3TTS.from_pretrained" in source
        assert "load_named_voices" in source
