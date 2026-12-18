"""The only file that talks to Gemini."""
import base64
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

ENV_FILE = Path(__file__).with_name(".env")
DEFAULT_MODEL = "gemini-flash-lite-latest"


class SetupError(Exception):
    pass


def ask_json(prompt, schema, image=None, mime_type="image/jpeg"):
    """Send a prompt (and optionally a photo) and get back a `schema` object."""
    load_dotenv(ENV_FILE, override=True)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise SetupError("No API key yet. In the project folder, make a file named .env with the line GEMINI_API_KEY=your_key and save it.")

    content = [{"type": "text", "text": prompt}]
    if image is not None:
        content.append({"type": "image", "mime_type": mime_type,
                        "data": base64.b64encode(image).decode("ascii")})

    # Keep the client open until the reply has arrived.
    options = types.HttpOptions(api_version="v1beta")  # needed for the "-latest" model names
    with genai.Client(api_key=key, http_options=options) as client:
        interaction = client.interactions.create(
            model=os.getenv("GEMINI_MODEL") or DEFAULT_MODEL,
            input=content,
            response_format={"type": "text", "mime_type": "application/json",
                             "schema": schema.model_json_schema()},
            store=False,
        )
    return schema.model_validate_json(interaction.output_text)
