// ============================================================
// PATCH for App.jsx — replace the hardcoded SERVICES object
// with environment-variable-driven URLs so local dev and
// production point at the right backends automatically.
//
// In your App.jsx, find and REPLACE this block:
//
//   const SERVICES = {
//     llm:      { url: "http://localhost:8003", ... },
//     ...
//   };
//
// WITH the block below:
// ============================================================

const SERVICES = {
  llm: {
    url:   import.meta.env.VITE_LLM_URL      ?? "http://localhost:8003",
    label: "LLM",
    color: "#185FA5",
    bg:    "#E6F1FB",
    icon:  "ti-brain",
  },
  stt: {
    url:   import.meta.env.VITE_STT_URL      ?? "http://localhost:8001",
    label: "STT",
    color: "#0F6E56",
    bg:    "#E1F5EE",
    icon:  "ti-microphone",
  },
  tts: {
    url:   import.meta.env.VITE_TTS_URL      ?? "http://localhost:8002",
    label: "TTS",
    color: "#854F0B",
    bg:    "#FAEEDA",
    icon:  "ti-volume",
  },
  pipeline: {
    url:   import.meta.env.VITE_PIPELINE_URL ?? "http://localhost:8000",
    label: "IVR Full",
    color: "#534AB7",
    bg:    "#EEEDFE",
    icon:  "ti-circuit-diode",
  },
};

// ─── Why import.meta.env? ──────────────────────────────────────────────────
// Vite replaces import.meta.env.VITE_* at BUILD TIME with the literal values
// from your .env.production file. The final JS bundle has no environment
// variable references — just the baked-in strings. This means you MUST
// rebuild (npm run build) whenever you change .env.production.
