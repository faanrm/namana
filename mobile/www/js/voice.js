export async function speak(text, lang, onEnd) {
  try {
    const res = await fetch("/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang }),
    });
    if (res.status === 200) {
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.onended = () => {
        URL.revokeObjectURL(url);
        if (onEnd) onEnd();
      };
      audio.onerror = () => {
        URL.revokeObjectURL(url);
        if (onEnd) onEnd();
      };
      await audio.play();
      return;
    }
  } catch {
    // fallback to browser speechSynthesis
  }

  if (!("speechSynthesis" in window)) {
    if (onEnd) onEnd();
    return;
  }
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = lang;
  utter.onend = () => {
    if (onEnd) onEnd();
  };
  utter.onerror = () => {
    if (onEnd) onEnd();
  };
  window.speechSynthesis.speak(utter);
}

export function startAlwaysListening(onAudioReady, onError) {
  let active = false;
  let stream = null;
  let audioCtx = null;
  let mediaRecorder = null;
  let silenceCheckId = null;

  async function listenOnce() {
    if (!active || !stream) return;
    const chunks = [];
    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunks.push(e.data);
    };

    const analyser = audioCtx.createAnalyser();
    analyser.fftSize = 512;
    const source = audioCtx.createMediaStreamSource(stream);
    source.connect(analyser);
    const data = new Uint8Array(analyser.fftSize);

    let hasSpoken = false;
    let lastSoundTime = Date.now();
    const startTime = Date.now();

    mediaRecorder.onstop = async () => {
      if (silenceCheckId) clearInterval(silenceCheckId);
      silenceCheckId = null;
      source.disconnect();
      if (!active) return;
      if (hasSpoken && chunks.length > 0) {
        const blob = new Blob(chunks, { type: "audio/webm" });
        await onAudioReady(blob, () => {
          if (active) listenOnce();
        });
      } else {
        listenOnce();
      }
    };

    mediaRecorder.start();

    silenceCheckId = setInterval(() => {
      if (!active || !mediaRecorder || mediaRecorder.state !== "recording") return;
      analyser.getByteTimeDomainData(data);
      let sum = 0;
      for (let i = 0; i < data.length; i++) {
        const v = (data[i] - 128) / 128;
        sum += v * v;
      }
      const rms = Math.sqrt(sum / data.length);
      const now = Date.now();
      if (rms > 0.025) {
        hasSpoken = true;
        lastSoundTime = now;
      }
      const silenceMs = now - lastSoundTime;
      const totalMs = now - startTime;
      if ((hasSpoken && silenceMs > 1400) || totalMs > 12000) {
        mediaRecorder.stop();
      }
    }, 150);
  }

  async function start() {
    if (active) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      onError("Microphone not supported.");
      return;
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      active = true;
      listenOnce();
    } catch {
      onError("Microphone permission denied.");
    }
  }

  return { start };
}
