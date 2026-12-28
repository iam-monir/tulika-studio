<div align="center">

# 🎨 Your Photo, in an Artist's Brushstroke

**Repaint your photo in the manner of any artwork.**

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-web_app-000000?logo=flask&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-AdaIN-EE4C2C?logo=pytorch&logoColor=white)

[**🌐 Live Demo**](https://tulika-studio.streamlit.app/)

<a href="#2-run">
  <img src="images/main.png" alt="Run">
</a>

| Original Photo | Painted Photo |
|:---:|:---:|
| <img src="images/before.jpg" alt="Original photo of a buffalo cart beside a field" width="420"> | <img src="images/after.jpg" alt="Painting-style version of the same scene" width="420"> |

<sub>Sample photo: NAF portraits</sub>

</div>

## ✨ Features

- 🖼️ Choose a style from built-in artworks, or upload your own style image.
- 🎚️ Adjust how strong the color effect is using the slider.
- ⚡ Choose from three detail levels: Fast, Balanced, or Fine.
- 🔒 Uploaded photos are processed in memory; the app does not save them to disk.

## ⚙️ How It Works

Your photo + Style image → VGG Encoder → AdaIN → Decoder → Painted photo

---

# Tulika Studio

## 2. Run

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
