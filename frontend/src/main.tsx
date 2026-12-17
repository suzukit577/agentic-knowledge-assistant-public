/** React WebデモをHTMLのroot要素へmountするentrypoint */

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";

const root = document.getElementById("root");

// 壊れたHTMLを黙って空画面にせず、開発時にmount契約の不一致を即座に示す
if (!root) {
  throw new Error("root element was not found");
}

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
