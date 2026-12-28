import base64
import io
import mimetypes
import re
import sys
import tempfile
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import app as web 

BRIDGE = """<script>
(() => {
  const send = (type, data) =>
    parent.postMessage({ isStreamlitMessage: true, type, ...data }, "*");
  const waiting = {};
  addEventListener("message", (e) => {
    if (e.data.type !== "streamlit:render") return;
    const r = e.data.args.result;
    if (r && waiting[r.id]) { waiting[r.id](r); delete waiting[r.id]; }
  });
  async function encode(file) {
    const img = await createImageBitmap(file);
    const k = Math.min(1, 1536 / Math.max(img.width, img.height));
    const c = document.createElement("canvas");
    c.width = Math.round(img.width * k);
    c.height = Math.round(img.height * k);
    const g = c.getContext("2d");
    g.fillStyle = "white";
    g.fillRect(0, 0, c.width, c.height);
    g.drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.92).split(",")[1];
  }
  const realFetch = window.fetch.bind(window);
  window.fetch = async (url, options) => {
    if (url !== "/api/paint") return realFetch(url, options);
    const form = options.body;
    const value = { id: Date.now() + "-" + Math.random(), fields: {}, files: {} };
    for (const [name, v] of form.entries()) {
      if (typeof v === "string") value.fields[name] = v;
      else if (v.size) value.files[name] = await encode(v);
    }
    const reply = new Promise((done) => (waiting[value.id] = done));
    send("streamlit:setComponentValue", { value, dataType: "json" });
    const r = await reply;
    if (r.status !== 200)
      return new Response(JSON.stringify({ error: r.error }), { status: r.status });
    return realFetch("data:image/png;base64," + r.image);
  };
  send("streamlit:componentReady", { apiVersion: 1 });
  send("streamlit:setFrameHeight", { height: 900 });
})();
</script>"""


def data_uri(match):
    path = ROOT / "static" / match.group(1)
    kind = mimetypes.guess_type(path.name)[0] or "text/plain"
    if path.suffix == ".js":
        kind = "text/javascript"
    if path.suffix in {".jpg", ".png"}:
        image = Image.open(path).convert("RGB")
        image.thumbnail((200, 200) if "presets" in path.parts else (1536, 1536))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=85)
        data, kind = buffer.getvalue(), "image/jpeg"
    else:
        data = path.read_bytes()
    return f"data:{kind};charset=utf-8;base64,{base64.b64encode(data).decode()}"


@st.cache_resource
def build_page():
    html = web.app.test_client().get("/").get_data(as_text=True)
    html = re.sub(r"/static/([^\"'?)\s]+)", data_uri, html)
    folder = Path(tempfile.mkdtemp())
    (folder / "index.html").write_text(
        html.replace("<head>", "<head>" + BRIDGE, 1), encoding="utf-8"
    )
    return components.declare_component("tulika", path=str(folder))


def paint(value):
    data = dict(value["fields"])
    for name, encoded in value["files"].items():
        data[name] = (io.BytesIO(base64.b64decode(encoded)), name + ".jpg")
    response = web.app.test_client().post("/api/paint", data=data)
    result = {"id": value["id"], "status": response.status_code}
    if response.status_code == 200:
        result["image"] = base64.b64encode(response.data).decode()
    else:
        result["error"] = (response.get_json(silent=True) or {}).get("error")
    return result


st.set_page_config(page_title="Tulika Studio", page_icon="🎨", layout="wide")
st.markdown(
    """<style>
    header, footer, [data-testid="stToolbar"] {display:none !important}
    .block-container, [data-testid="stMainBlockContainer"]
      {padding:0 !important; max-width:100% !important}
    [data-testid="stVerticalBlock"] {gap:0 !important}
    iframe {height:100vh !important; width:100% !important; display:block}
    </style>""",
    unsafe_allow_html=True,
)

value = build_page()(result=st.session_state.get("result"), key="page", default=None)
if value and value["id"] != st.session_state.get("done"):
    st.session_state.result = paint(value)
    st.session_state.done = value["id"]
    st.rerun()
