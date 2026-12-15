export function addMessage(role, text) {
  const panel = document.getElementById("chatPanel");
  const div = document.createElement("div");
  div.className = "msg " + role;
  div.textContent = text;
  panel.appendChild(div);
  panel.scrollTop = panel.scrollHeight;
}

export function showLoading(label = "Thinking...") {
  hideLoading();
  const panel = document.getElementById("chatPanel");
  const div = document.createElement("div");
  div.id = "loadingMsg";
  div.className = "msg bot";
  div.textContent = label;
  panel.appendChild(div);
  panel.scrollTop = panel.scrollHeight;
}

export function hideLoading() {
  const existing = document.getElementById("loadingMsg");
  if (existing) existing.remove();
}

export function addPlacesMap(places, userLat, userLon) {
  if (!window.L || !Array.isArray(places) || !places.length) return;
  const panel = document.getElementById("chatPanel");
  const container = document.createElement("div");
  container.className = "map-card";
  panel.appendChild(container);
  panel.scrollTop = panel.scrollHeight;

  const first = places[0];
  const map = window.L.map(container).setView([userLat ?? first.lat, userLon ?? first.lon], 14);
  window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap",
  }).addTo(map);

  let routeLayer = null;

  async function drawRoute(destLat, destLon, destName) {
    if (userLat == null || userLon == null) return;
    try {
      const url =
        `https://router.project-osrm.org/route/v1/foot/${userLon},${userLat};${destLon},${destLat}` +
        `?overview=full&geometries=geojson`;
      const res = await fetch(url);
      const data = await res.json();
      if (!data.routes || !data.routes.length) return;
      const route = data.routes[0];
      const coords = route.geometry.coordinates.map(([lon, lat]) => [lat, lon]);
      if (routeLayer) map.removeLayer(routeLayer);
      routeLayer = window.L.polyline(coords, { color: "#000000", weight: 4 }).addTo(map);
      map.fitBounds(routeLayer.getBounds(), { padding: [20, 20] });
      const mins = Math.max(1, Math.round(route.duration / 60));
      const km = (route.distance / 1000).toFixed(2);
      addMessage("bot", `Route to ${destName}: ${km} km (~${mins} min walk).`);
    } catch {
      // ignore routing error
    }
  }

  const bounds = [];
  if (userLat != null && userLon != null) {
    window.L.circleMarker([userLat, userLon], { radius: 6, color: "#000", fillColor: "#000", fillOpacity: 1 })
      .addTo(map)
      .bindPopup("You");
    bounds.push([userLat, userLon]);
  }
  places.forEach((p, idx) => {
    if (p.lat == null || p.lon == null) return;
    const marker = window.L.marker([p.lat, p.lon]).addTo(map);
    marker.bindPopup(`${p.name} (${p.distance_m} m) — Tap for route`);
    marker.on("click", () => drawRoute(p.lat, p.lon, p.name));
    bounds.push([p.lat, p.lon]);
    if (idx === 0 && userLat != null && userLon != null) {
      drawRoute(p.lat, p.lon, p.name);
    }
  });
  if (bounds.length > 1) {
    map.fitBounds(bounds, { padding: [20, 20] });
  }
}

export function showConfirmation(text) {
  document.getElementById("confirmText").textContent = text;
  document.getElementById("confirmBox").style.display = "block";
}

export function hideConfirmation() {
  document.getElementById("confirmBox").style.display = "none";
}

export function addObjectCards(objects) {
  if (!Array.isArray(objects) || !objects.length) return;
  const panel = document.getElementById("chatPanel");
  objects.forEach((o) => {
    if (!o.image_url) return;
    const card = document.createElement("div");
    card.className = "msg bot";
    const title = document.createElement("div");
    title.textContent = o.object + ": " + o.location;
    const img = document.createElement("img");
    img.className = "obj-thumb";
    img.src = o.image_url;
    img.alt = o.object;
    card.appendChild(title);
    card.appendChild(img);
    panel.appendChild(card);
  });
  panel.scrollTop = panel.scrollHeight;
}

export function renderState(state) {
  renderList("remindersList", state.reminders || [], (r) => r.text + " (" + r.when + ")");
  renderList("shoppingList", state.shopping_list || [], (s) => s.item + " x" + s.quantity);
  renderObjects("objectsList", state.objects || []);
  renderList("medsList", state.medications || [], (m) => m.medicine + " (" + m.schedule + ")");
}

function renderObjects(id, items) {
  const el = document.getElementById(id);
  if (!items.length) {
    el.className = "empty";
    el.textContent = "None";
    return;
  }
  el.className = "";
  el.innerHTML = "";
  items.forEach((o) => {
    const row = document.createElement("div");
    row.className = "list-item";
    const txt = document.createElement("div");
    txt.textContent = o.object + ": " + o.location;
    row.appendChild(txt);
    if (o.image_url) {
      const img = document.createElement("img");
      img.className = "obj-thumb";
      img.src = o.image_url;
      img.alt = o.object;
      row.appendChild(img);
    }
    el.appendChild(row);
  });
}

function renderList(id, items, fmt) {
  const el = document.getElementById(id);
  if (!items.length) {
    el.className = "empty";
    el.textContent = "None";
    return;
  }
  el.className = "";
  el.innerHTML = "";
  items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "list-item";
    row.textContent = fmt(item);
    el.appendChild(row);
  });
}

export function initTabs(onSavedTabOpen) {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(btn.dataset.tab).classList.add("active");
      if (btn.dataset.tab === "dataPanel") onSavedTabOpen();
    };
  });
}
