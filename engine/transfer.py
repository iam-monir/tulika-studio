"""Image in, painted image out."""
import threading

import torch
from PIL import Image
from torchvision.transforms import functional as TF

from .model import Decoder, Encoder, adain


def fit(image, short_side):
    """Resize the shorter side to `short_side`, capping the longer side at 2x.

    Small images are not enlarged. The cap stops panoramas from using up memory.
    """
    w, h = image.size
    scale = min(short_side / min(w, h), 2 * short_side / max(w, h), 1.0)
    size = (max(32, round(w * scale)), max(32, round(h * scale)))
    return image.resize(size, Image.Resampling.LANCZOS)


class StyleEngine:
    def __init__(self, vgg_path, decoder_path):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.encoder = Encoder(vgg_path).to(self.device).eval()

        decoder = Decoder()
        decoder.load_state_dict(
            torch.load(decoder_path, map_location="cpu", weights_only=True)
        )
        self.decoder = decoder.to(self.device).eval()

        # One painting at a time, so parallel requests cannot exhaust memory.
        self._lock = threading.Lock()

    @torch.inference_mode()
    def paint(self, photo, style, strength=1.0, size=512):
        photo = fit(photo, size)
        style = fit(style, size)

        with self._lock:
            content = self.encoder(self._tensor(photo))[-1]
            target = adain(content, self.encoder(self._tensor(style))[-1])
            mixed = strength * target + (1 - strength) * content
            output = self.decoder(mixed)[0].clamp(0, 1).cpu()

        # The network rounds sizes up to a multiple of 8; crop the extra edge.
        width, height = photo.size
        return TF.to_pil_image(output[:, :height, :width])

    def _tensor(self, image):
        return TF.to_tensor(image).unsqueeze(0).to(self.device)
