const $ = (id) => document.getElementById(id);

const form = $("form");
const photoInput = $("photo");
const styleInput = $("style");
let photoFile = null;
let photoUrl = null;
let styleUrl = null;
let resultUrl = null;

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

function setRatio(img) {
  const apply = () =>
    $("frame").style.setProperty("--ratio", img.naturalWidth / img.naturalHeight);
  if (img.complete && img.naturalWidth) apply();
  else img.addEventListener("load", apply, { once: true });
}

/* Photo: pick, drop or use the sample */
function setPhoto(file) {
  if (!file) return;
  if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
    return showError("Use a JPG, PNG or WEBP image.");
  }
  showError("");
  photoFile = file;
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = URL.createObjectURL(file);

  $("photo-thumb").src = photoUrl;
  $("photo-thumb").hidden = false;
  $("photo-name").textContent = file.name;

  // Show the untouched photo on the wall until it is painted.
  $("after").src = photoUrl;
  $("before").src = photoUrl;
  $("compare").classList.add("single");
  $("download").hidden = true;
  $("caption").textContent = "Your photo. Pick a style, then select Paint photo.";
  setRatio($("after"));
}

photoInput.addEventListener("change", () => setPhoto(photoInput.files[0]));

const drop = $("photo-drop");
["dragenter", "dragover"].forEach((type) =>
  drop.addEventListener(type, (event) => {
    event.preventDefault();
    drop.classList.add("over");
  })
);
["dragleave", "drop"].forEach((type) =>
  drop.addEventListener(type, (event) => {
    event.preventDefault();
    drop.classList.remove("over");
  })
);
drop.addEventListener("drop", (event) => setPhoto(event.dataTransfer.files[0]));

$("use-sample").addEventListener("click", async (event) => {
  const response = await fetch(event.target.dataset.src);
  const blob = await response.blob();
  setPhoto(new File([blob], "sample-photo.jpg", { type: "image/jpeg" }));
});

/* Style: a preset swatch or the user's own image */
function updateStyleName() {
  const radio = form.querySelector('input[name="preset"]:checked');
  $("style-name").textContent = radio.value
    ? radio.closest("label").title
    : styleInput.files[0]?.name ?? "Upload your own style";
}

form.querySelectorAll('input[name="preset"]').forEach((radio) =>
  radio.addEventListener("change", updateStyleName)
);

$("own-radio").addEventListener("click", () => styleInput.click());

styleInput.addEventListener("change", () => {
  const file = styleInput.files[0];
  if (!file) return;
  if (styleUrl) URL.revokeObjectURL(styleUrl);
  styleUrl = URL.createObjectURL(file);
  $("own-thumb").src = styleUrl;
  $("own-thumb").hidden = false;
  $("own-plus").hidden = true;
  $("own-radio").checked = true;
  updateStyleName();
});

/* Sliders */
$("strength").addEventListener("input", (event) => {
  $("strength-out").textContent = `${Math.round(event.target.value * 100)}%`;
});

$("split").addEventListener("input", (event) => {
  $("compare").style.setProperty("--split", `${event.target.value}%`);
});

/* Paint */
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!photoFile) return showError("Add a photo first.");

  const data = new FormData(form);
  data.set("photo", photoFile);
  // Only send the uploaded style when it is the selected one.
  if (data.get("preset")) data.delete("style");

  showError("");
  $("submit").disabled = true;
  $("busy").hidden = false;
  if (window.matchMedia("(max-width: 800px)").matches) {
    $("frame").scrollIntoView({ block: "center" });
  }

  const sentPhotoUrl = photoUrl;
  try {
    const response = await fetch("/api/paint", { method: "POST", body: data });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.error || "Painting failed. Try again.");
    }
    const blob = await response.blob();
    if (sentPhotoUrl !== photoUrl) return; // the photo changed while waiting

    if (resultUrl) URL.revokeObjectURL(resultUrl);
    resultUrl = URL.createObjectURL(blob);
    $("after").src = resultUrl;
    $("compare").classList.remove("single");
    $("download").href = resultUrl;
    $("download").hidden = false;
    $("caption").textContent = "Drag across the picture to compare.";
  } catch (error) {
    showError(
      error instanceof TypeError
        ? "Cannot reach the server. Check that it is running."
        : error.message
    );
    $("error").scrollIntoView({ block: "nearest" });
  } finally {
    $("submit").disabled = false;
    $("busy").hidden = true;
  }
});

updateStyleName();
setRatio($("before"));
