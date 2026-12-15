let coords = { lat: null, lon: null };

export function initGps(statusEl) {
  if (!navigator.geolocation) {
    statusEl.textContent = "GPS: unsupported";
    return;
  }
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      coords = { lat: pos.coords.latitude, lon: pos.coords.longitude };
      statusEl.textContent = "GPS: " + coords.lat.toFixed(4) + ", " + coords.lon.toFixed(4);
    },
    () => {
      statusEl.textContent = "GPS: unavailable";
    },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
  );
}

export function getCoords() {
  return coords;
}
