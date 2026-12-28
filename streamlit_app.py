from pathlib import Path
import io
import streamlit as st
from PIL import Image, ImageOps
from engine import StyleEngine

BASE = Path(__file__).parent
PRESETS = BASE / "static" / "presets"
if not PRESETS.exists():
    PRESETS = BASE / "public" / "static" / "presets"

@st.cache_resource
def load_engine():
    w = BASE / "weights"
    return StyleEngine(w / "vgg_normalised.pth", w / "decoder_final.pth")

def read(f):
    return ImageOps.exif_transpose(Image.open(f)).convert("RGB")

st.title("🎨 Tulika Studio")
types = ["jpg", "jpeg", "png", "webp"]
photo = st.file_uploader("Your photo", type=types)
own = st.file_uploader("Your style image (optional)", type=types)
names = {p.stem.replace("-", " ").title(): p for p in sorted(PRESETS.glob("*.jpg"))}
choice = st.selectbox("Or choose a style", list(names))
st.image(str(names[choice]), width=200)
strength = st.slider("Strength", 0.0, 1.0, 1.0)
size = st.radio("Detail", [384, 512], horizontal=True)

if st.button("Paint photo", disabled=photo is None):
    with st.spinner("Painting..."):
        result = load_engine().paint(read(photo), read(own or names[choice]), strength, size)
    st.image(result)
    buf = io.BytesIO()
    result.save(buf, "PNG")
    st.download_button("Download", buf.getvalue(), "painting.png", "image/png")
