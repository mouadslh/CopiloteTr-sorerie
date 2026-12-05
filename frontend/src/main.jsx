import React from "react";
import { createRoot } from "react-dom/client";
import TadbirApp from "./App.jsx";
import "./styles.css";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <TadbirApp />
  </React.StrictMode>,
);
