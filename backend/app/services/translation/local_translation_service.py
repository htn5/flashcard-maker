import logging
import os
from pathlib import Path

from transformers import (
    AutoTokenizer,
    TFAutoModelForSeq2SeqLM,
)


logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[4]


class LocalTranslationService:
    def __init__(self):
        model_path = Path(
            os.getenv("TRANSLATION_MODEL_PATH", "./models/vi-en")
        )

        if not model_path.is_absolute():
            model_path = PROJECT_ROOT / model_path

        self.model_path = model_path
        self.tokenizer = None
        self.model = None

    def load(self):
        """Load the translation model into memory."""
        logger.info("Loading Vietnamese translation tokenizer...")

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_path,
            local_files_only=True,
        )

        logger.info("Loading Vietnamese translation model...")

        self.model = TFAutoModelForSeq2SeqLM.from_pretrained(
            self.model_path,
            local_files_only=True,
        )

        logger.info("Vietnamese translation model ready.")

    def translate(self, text: str) -> str:
        """Translate Vietnamese text into English."""

        if self.model is None or self.tokenizer is None:
            raise RuntimeError("Translation model has not been loaded.")

        if not text or not text.strip():
            return ""

        inputs = self.tokenizer(
            text,
            return_tensors="tf",
            truncation=True,
            max_length=512,
        )

        outputs = self.model.generate(
            **inputs,
            max_new_tokens=128,
            num_beams=4,
        )

        return self.tokenizer.decode(
            outputs[0].numpy(),
            skip_special_tokens=True,
        )
