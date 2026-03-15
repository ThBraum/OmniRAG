const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

/**
 * @param {string} path
 * @param {RequestInit} [options]
 */
async function request(path, options = {}) {
	const response = await fetch(`${API_BASE_URL}${path}`, options);
	const isJson = response.headers.get("content-type")?.includes("application/json");
	const payload = isJson ? await response.json() : null;

	if (!response.ok) {
		throw new Error(payload?.detail || "A requisição falhou.");
	}

	return payload;
}

export const api = {
	listDocuments() {
		return request("/documents");
	},
	/** @param {File} file */
	uploadDocument(file) {
		const formData = new FormData();
		formData.append("file", file);
		return request("/documents/upload", {
			method: "POST",
			body: formData,
		});
	},
	/** @param {string} url */
	createDocumentFromUrl(url) {
		return request("/documents/from-url", {
			method: "POST",
			headers: {
				"Content-Type": "application/json",
			},
			body: JSON.stringify({ url }),
		});
	},
	/** @param {string} question */
	query(question, topK = 3) {
		return request("/query", {
			method: "POST",
			headers: {
				"Content-Type": "application/json",
			},
			body: JSON.stringify({ question, top_k: topK }),
		});
	},
};
