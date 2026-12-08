"""AI helpers for generating images."""

from __future__ import annotations

import torch
from diffusers import StableDiffusionXLPipeline
from PIL import Image

from gfd2anki.entries import BasicEntry

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


def get_diffusion_pipeline() -> StableDiffusionXLPipeline:
    """Load the Stable Diffusion pipeline configured for the current device."""
    model_id = "stabilityai/sdxl-turbo"
    if DEVICE == "cuda":
        pipeline = StableDiffusionXLPipeline.from_pretrained(
            model_id,
            dtype=torch.float16,
            variant="fp16",
        ).to(DEVICE)
    else:
        pipeline = StableDiffusionXLPipeline.from_pretrained(
            model_id,
            dtype=torch.float32,
        ).to(DEVICE)
    pipeline.enable_attention_slicing()

    return pipeline


def gen_basic_image_from(
    basic_entry: BasicEntry,
    num_inference_steps: int,
    pipeline: StableDiffusionXLPipeline,
) -> Image.Image:
    """Generate a simple illustrative image for a dictionary entry."""

    def is_adjective(part_of_speech: str) -> bool:
        return "adj" in part_of_speech

    def is_noun(part_of_speech: str) -> bool:
        parts_of_speech = [
            token.strip()
            for part in part_of_speech.split(";")
            for token in part.split("/")
        ]
        noun_markers = {"m", "f", "n", "mpl", "fpl", "npl"}
        return any(part in noun_markers for part in parts_of_speech)

    def is_verb(part_of_speech: str) -> bool:
        return "vb" in part_of_speech

    def is_adverb(part_of_speech: str) -> bool:
        return "adv" in part_of_speech

    def get_image(prompt: str, num_inference_steps: int) -> Image.Image:
        return pipeline(
            prompt,
            num_inference_steps=num_inference_steps,
            height=512,
            width=512,
            guidance_scale=0.0,
        ).images[0]

    if is_adjective(basic_entry.part_of_speech):
        prompt = f"simple illustration of a {basic_entry.english_word} object, no text"
        return get_image(prompt, num_inference_steps)

    if is_noun(basic_entry.part_of_speech):
        prompt = f"simple illustration of the {basic_entry.english_word}, no text"
        return get_image(prompt, num_inference_steps)

    if is_verb(basic_entry.part_of_speech):
        prompt = (
            f"simple illustration of someone {basic_entry.english_word}ing, no text"
        )
        return get_image(prompt, num_inference_steps)

    if is_adverb(basic_entry.part_of_speech):
        prompt = (
            f"simple illustration of a {basic_entry.english_word} done action, no text"
        )
        return get_image(prompt, num_inference_steps)

    prompt = f"simple illustration symbolizing {basic_entry.english_word}, no text"
    return get_image(prompt, num_inference_steps)


def gen_basic_image(prompt: str, num_inference_steps: int) -> Image.Image:
    pipeline = get_diffusion_pipeline()
    return pipeline(
        prompt,
        num_inference_steps=num_inference_steps,
        height=512,
        width=512,
        guidance_scale=0.0,
    ).images[0]
