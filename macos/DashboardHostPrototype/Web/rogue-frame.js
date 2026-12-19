"use strict";

window.webkit.messageHandlers.quantumAI.postMessage({ operation: "health" })
  .then(() => parent.postMessage({ type: "quantum-ai-subframe-allowed" }, "*"))
  .catch(() => parent.postMessage({ type: "quantum-ai-subframe-rejected" }, "*"));
