import os
from pathlib import Path

from dotenv import load_dotenv
from huggingface_hub import snapshot_download

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_ID = "Helsinki-NLP/opus-mt-vi-en"

# The service loads the TensorFlow weights only (tf_model.h5).
MODEL_FILES = [
    "config.json",
    "generation_config.json",
    "tf_model.h5",
    "source.spm",
    "target.spm",
    "tokenizer_config.json",
    "vocab.json",
]


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")

    model_path = Path(os.getenv("TRANSLATION_MODEL_PATH", "./models/vi-en"))

    if not model_path.is_absolute():
        model_path = PROJECT_ROOT / model_path

    print(f"Downloading model to: {model_path}")

    snapshot_download(
        repo_id=MODEL_ID,
        local_dir=str(model_path),
        allow_patterns=MODEL_FILES,
    )

    print("Model download complete!")


if __name__ == "__main__":
    main()
