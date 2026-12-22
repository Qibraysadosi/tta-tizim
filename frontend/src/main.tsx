import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter } from "react-router-dom";
import { createQueryClient } from "./api/query";
import { App } from "./App";
import { language } from "./i18n";
import "./index.css";
import { startTheme } from "./lib/theme";
import { routes } from "./routes";

const container = document.getElementById("root");
if (!container) throw new Error("#root element is missing");

startTheme();
document.documentElement.lang = language.locale;

createRoot(container).render(
  <StrictMode>
    <App queryClient={createQueryClient()} router={createBrowserRouter(routes)} />
  </StrictMode>,
);
