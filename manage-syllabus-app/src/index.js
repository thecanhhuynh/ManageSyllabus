import React from "react";
import ReactDOM from "react-dom/client";
import "antd/dist/reset.css";
import "bootstrap/dist/css/bootstrap.min.css";
import "./index.css";
import App from "./App";
import reportWebVitals from "./reportWebVitals";

const isResizeObserverError = (msg) => {
  if (typeof msg !== "string") return false;
  return (
    msg.includes("ResizeObserver loop") ||
    msg.includes("undelivered notifications")
  );
};

window.addEventListener(
  "error",
  (e) => {
    const msg = e?.message || e?.error?.message;
    if (!isResizeObserverError(msg)) return;
    e.stopImmediatePropagation();
    e.stopPropagation();
    e.preventDefault();
    const overlay = document.getElementById("webpack-dev-server-client-overlay");
    if (overlay) overlay.style.display = "none";
  },
  true
);

window.addEventListener(
  "unhandledrejection",
  (e) => {
    const msg = e?.reason?.message || e?.reason;
    if (!isResizeObserverError(msg)) return;
    e.stopImmediatePropagation();
    e.stopPropagation();
    e.preventDefault();
  },
  true
);

const originalConsoleError = console.error;
console.error = (...args) => {
  const hasResizeError = args.some((arg) => {
    const msg = typeof arg === "object" ? arg?.message : String(arg);
    return isResizeObserverError(msg);
  });
  if (hasResizeError) return;
  originalConsoleError.apply(console, args);
};

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);

reportWebVitals();
