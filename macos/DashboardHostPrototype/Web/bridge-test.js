"use strict";

document.body.dataset.bridgeResult = "pending";
document.body.dataset.subframeResult = "pending";
document.body.dataset.unsupportedOperationResult = "pending";

const frame = document.getElementById("rogue");
const externalFrame = document.createElement("iframe");
externalFrame.src = "https://blocked.invalid/navigation-probe";
externalFrame.title = "external navigation must be blocked";
document.body.appendChild(externalFrame);
window.addEventListener("message", (event) => {
  if (event.source !== frame.contentWindow) return;
  if (event.data && event.data.type === "quantum-ai-subframe-rejected") {
    document.body.dataset.subframeResult = "denied";
  }
});

window.webkit.messageHandlers.quantumAI.postMessage({ operation: "health" })
  .then((result) => {
    document.body.dataset.bridgeResult = result && result.status === "ok"
      ? result.value
      : "unexpected-response";
  })
  .catch(() => {
    document.body.dataset.bridgeResult = "failed";
  });

window.webkit.messageHandlers.quantumAI.postMessage({ operation: "run-shell" })
  .then(() => {
    document.body.dataset.unsupportedOperationResult = "unexpectedly-allowed";
  })
  .catch(() => {
    document.body.dataset.unsupportedOperationResult = "denied";
  });
