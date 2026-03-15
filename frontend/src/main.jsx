import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import "./styles.css";

const container = document.getElementById("root");

if (!container) {
	throw new Error("Elemento raiz não encontrado.");
}

ReactDOM.createRoot(container).render(
	<React.StrictMode>
		<App />
	</React.StrictMode>,
);
