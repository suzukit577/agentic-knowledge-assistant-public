import { LanguageProvider } from "./LanguageButton";
/** Mount the React demo in the page root. */

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";

const root = document.getElementById("root");

// Report a missing mount point immediately instead of leaving an empty page.
if (!root) {
  throw new Error("root element was not found");
}

createRoot(root).render(
  <StrictMode>
    <LanguageProvider>
      <App />
    </LanguageProvider>
  </StrictMode>,
);
