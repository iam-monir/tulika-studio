"""Tulika Studio: web server."""
import io
import math
import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import HTTPException

from engine import StyleEngine

BASE = Path(__file__).resolve().parent
PRESET_DIR = BASE / "static" / "presets"
VGG_PATH = os.environ.get("VGG_PATH", BASE / "weights" / "vgg_normalised.pth")
DECODER_PATH = os.environ.get("DECODER_PATH", BASE / "weights" / "decoder_final.pth")
SIZES = {384, 512, 768}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024  # whole request
Image.MAX_IMAGE_PIXELS = 40_000_000

engine = StyleEngine(VGG_PATH, DECODER_PATH)


def presets():
    """Every JPG in static/presets appears in the style picker."""
    return [
        {"id": path.stem, "name": path.stem.replace("-", " ").capitalize()}
        for path in sorted(PRESET_DIR.glob("*.jpg"))
    ]


def read_image(source):
    """Open an upload or file as an upright RGB image on a white background."""
    try:
        image = Image.open(source)
        if image.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError("Use a JPG, PNG or WEBP image.")
        image = ImageOps.exif_transpose(image).convert("RGBA")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("That file could not be read. Try another image.")

    canvas = Image.new("RGBA", image.size, "white")
    canvas.alpha_composite(image)
    return canvas.convert("RGB")


def style_from_request():
    upload = request.files.get("style")
    if upload and upload.filename:
        return read_image(upload.stream)

    chosen = request.form.get("preset", "")
    if chosen in {p["id"] for p in presets()}:
        return read_image(PRESET_DIR / f"{chosen}.jpg")

    raise ValueError("Choose a painting or upload your own style image.")


@app.get("/")
def index():
    return render_template("index.html", presets=presets())


@app.post("/api/paint")
def paint():
    """Uploads are processed in memory and are never written to disk."""
    try:
        photo_file = request.files.get("photo")
        if not photo_file or not photo_file.filename:
            raise ValueError("Add a photo first.")

        strength = float(request.form.get("strength", 1))
        size = int(request.form.get("size", 512))
        if not math.isfinite(strength) or not 0 <= strength <= 1 or size not in SIZES:
            raise ValueError("Strength or size is out of range.")

        result = engine.paint(
            read_image(photo_file.stream), style_from_request(), strength, size
        )
    except ValueError as error:
        return jsonify(error=str(error)), 400

    buffer = io.BytesIO()
    result.save(buffer, "PNG")
    buffer.seek(0)
    return send_file(buffer, mimetype="image/png")


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="Images are too large. Keep the total under 12 MB."), 413


@app.errorhandler(Exception)
def unexpected(error):
    if isinstance(error, HTTPException):
        return error
    app.logger.exception("Painting failed")
    return jsonify(error="Painting failed. Try a smaller output size."), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
