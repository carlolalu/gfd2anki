import torch
from diffusers import StableDiffusionXLPipeline
from collections.abc import Iterable
from gfd2anki.entries import BasicEntry
import argparse
import json
from pathlib import Path


def create_images(basic_entries: Iterable[BasicEntry], output_dir_path: Path):
    pipeline = StableDiffusionXLPipeline.from_pretrained(
        "segmind/SSD-1B", torch_dtype=torch.float16, use_safetensors=True, variant="fp16"
    ).to("cpu")

    for basic_entry in basic_entries:
        print(f"Processing entry number {basic_entry.frequency_rank}")

        prompt = f"A simple image of the meaning of {basic_entry.english_word}."
        image = pipeline(prompt, num_inference_steps=8).images[0]
        image.save(output_dir_path.joinpath(f"{basic_entry.frequency_rank}"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create an appropriate image for each of the dictionary entries involved."
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path to the source JSON file with the dictionary entries.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Path to the directory of the images.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path: Path = args.input
    output_dir_path: Path = args.output_dir

    if not input_path.is_file():
        raise FileNotFoundError(f"Input JSON not found: {input_path}")

    output_dir_path.parent.mkdir(parents=True, exist_ok=True)

    with open(input_path, "r") as file:
        data = json.load(file)
        entries = [BasicEntry.from_dict(d) for d in data]
        create_images(iter(entries), output_dir_path)
    
    print("Created images for each of the given json entries.")


if __name__ == "__main__":
    main()