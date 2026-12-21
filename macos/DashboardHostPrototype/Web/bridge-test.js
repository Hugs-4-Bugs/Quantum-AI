"use strict";

document.body.dataset.bridgeResult = "pending";
document.body.dataset.subframeResult = "pending";
document.body.dataset.unsupportedOperationResult = "pending";
document.body.dataset.authorizationProofResult = "pending";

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
  .catch((error) => {
    document.body.dataset.bridgeResult = "failed";
    document.body.dataset.bridgeError = String(error && error.message ? error.message : error).slice(0, 500);
  });

const proofBody = JSON.stringify({ scope: "mail" });
window.webkit.messageHandlers.quantumAI.postMessage({
  operation: "authorize",
  method: "POST",
  target: "/api/refresh?source=bridge-proof-test",
  body: proofBody
}).then((result) => {
  document.body.dataset.authorizationProofResult =
    result && typeof result.authorization === "string" && result.authorization.length > 20
      ? "issued"
      : "invalid";
}).catch((error) => {
  document.body.dataset.authorizationProofResult = "denied";
  document.body.dataset.authorizationError = String(error && error.message ? error.message : error).slice(0, 500);
});

window.webkit.messageHandlers.quantumAI.postMessage({ operation: "run-shell" })
  .then(() => {
    document.body.dataset.unsupportedOperationResult = "unexpectedly-allowed";
  })
  .catch(() => {
    document.body.dataset.unsupportedOperationResult = "denied";
  });
