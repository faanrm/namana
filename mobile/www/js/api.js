const API_BASE = "";

export async function postChat(text, lat, lon) {
  const res = await fetch(API_BASE + "/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, lat, lon }),
  });
  return res.json();
}

export async function postConfirm(approved) {
  const res = await fetch(API_BASE + "/confirm", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approved }),
  });
  return res.json();
}

export async function fetchState() {
  const res = await fetch(API_BASE + "/state");
  return res.json();
}

export async function postTranscribe(blob, language) {
  const form = new FormData();
  form.append("file", blob, "recording.webm");
  form.append("language", language);
  const res = await fetch(API_BASE + "/transcribe", { method: "POST", body: form });
  return res.json();
}

export async function postObjectPhoto(objectName, location, file) {
  const form = new FormData();
  form.append("object_name", objectName);
  form.append("location", location);
  form.append("file", file);
  const res = await fetch(API_BASE + "/objects/photo", { method: "POST", body: form });
  return res.json();
}
