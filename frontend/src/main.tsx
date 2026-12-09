import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const root = document.getElementById("root");
if (!root) {
  throw new Error("Missing root element");
}

createRoot(root).render(
  <StrictMode>
    <main>
      <h1>Flow Studio</h1>
      <p>初始工程已就绪。开发需求见仓库中的 TASK.md。</p>
    </main>
  </StrictMode>,
);
