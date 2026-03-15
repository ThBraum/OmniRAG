import { useEffect, useMemo, useState, useRef } from "react";
import { DocumentList } from "./components/DocumentList.jsx";
import { QueryResult } from "./components/QueryResult.jsx";
import { api } from "./services/api.js";

const initialState = {
	uploadLoading: false,
	urlLoading: false,
	queryLoading: false,
	error: "",
	success: "",
};

function getErrorMessage(error, fallbackMessage) {
	return error instanceof Error ? error.message : fallbackMessage;
}

export default function App() {
	const [documents, setDocuments] = useState([]);
	const [file, setFile] = useState(/** @type {File | null} */ (null));
	const fileInputRef = useRef(null);
	const [url, setUrl] = useState("");
	const [question, setQuestion] = useState("");
	const [queryResult, setQueryResult] = useState(null);
	const [state, setState] = useState(initialState);

	const hasDocuments = useMemo(() => documents.length > 0, [documents]);

	async function loadDocuments() {
		try {
			const data = await api.listDocuments();
			setDocuments(data);
		} catch (error) {
			setState((current) => ({
				...current,
				error: getErrorMessage(error, "Não foi possível carregar os documentos."),
			}));
		}
	}

	useEffect(() => {
		loadDocuments();
	}, []);

	/** @param {SubmitEvent & { currentTarget: HTMLFormElement }} event */
	async function handleUpload(event) {
		event.preventDefault();
		if (!file) {
			setState((current) => ({
				...current,
				error: "Selecione um arquivo antes de enviar.",
				success: "",
			}));
			return;
		}

		setState((current) => ({ ...current, uploadLoading: true, error: "", success: "" }));
		try {
			await api.uploadDocument(file);
			setFile(null);
			if (fileInputRef.current) fileInputRef.current.value = "";
			await loadDocuments();
			setState((current) => ({
				...current,
				uploadLoading: false,
				success: "Arquivo processado com sucesso.",
			}));
		} catch (error) {
			setState((current) => ({
				...current,
				uploadLoading: false,
				error: getErrorMessage(error, "Falha no upload."),
			}));
		}
	}

	/** @param {SubmitEvent & { currentTarget: HTMLFormElement }} event */
	async function handleImportUrl(event) {
		event.preventDefault();
		if (!url.trim()) {
			setState((current) => ({ ...current, error: "Informe uma URL válida.", success: "" }));
			return;
		}

		setState((current) => ({ ...current, urlLoading: true, error: "", success: "" }));
		try {
			await api.createDocumentFromUrl(url);
			setUrl("");
			await loadDocuments();
			setState((current) => ({
				...current,
				urlLoading: false,
				success: "URL processada com sucesso.",
			}));
		} catch (error) {
			setState((current) => ({
				...current,
				urlLoading: false,
				error: getErrorMessage(error, "Falha ao importar URL."),
			}));
		}
	}

	/** @param {SubmitEvent & { currentTarget: HTMLFormElement }} event */
	async function handleQuery(event) {
		event.preventDefault();
		if (!question.trim()) {
			setState((current) => ({
				...current,
				error: "Digite uma pergunta antes de consultar.",
				success: "",
			}));
			return;
		}

		setState((current) => ({ ...current, queryLoading: true, error: "", success: "" }));
		try {
			const result = await api.query(question);
			setQueryResult(result);
			setState((current) => ({
				...current,
				queryLoading: false,
				success: "Resposta gerada com sucesso.",
			}));
		} catch (error) {
			setState((current) => ({
				...current,
				queryLoading: false,
				error: getErrorMessage(error, "Falha ao consultar documentos."),
			}));
		}
	}

	return (
		<main className="page">
			<header className="hero">
				<div>
					<p className="eyebrow">MVP RAG</p>
					<h1>OmniRAG</h1>
					<p className="subtitle">
						Envie documentos, importe páginas web e faça perguntas em linguagem natural.
					</p>
				</div>
				<div className="status-card">
					<strong>{documents.length}</strong>
					<span>documentos indexados</span>
				</div>
			</header>

			{(state.error || state.success) && (
				<section className={`alert ${state.error ? "alert-error" : "alert-success"}`}>
					{state.error || state.success}
				</section>
			)}

			<section className="grid two-columns">
				<form className="card" onSubmit={handleUpload}>
					<h2>Upload de arquivo</h2>
					<p>Tipos aceitos: PDF, DOCX, MD e TXT.</p>
					<input
						type="file"
						accept=".pdf,.docx,.md,.txt"
						ref={fileInputRef}
						onChange={(event) => setFile(event.target.files?.[0] ?? null)}
					/>
					<button type="submit" disabled={state.uploadLoading}>
						{state.uploadLoading ? "Enviando..." : "Enviar arquivo"}
					</button>
				</form>

				<form className="card" onSubmit={handleImportUrl}>
					<h2>Importar URL</h2>
					<p>Use links de documentação, blog, wiki, help center ou notícia.</p>
					<input
						type="url"
						placeholder="https://exemplo.com/artigo"
						value={url}
						onChange={(event) => setUrl(event.target.value)}
					/>
					<button type="submit" disabled={state.urlLoading}>
						{state.urlLoading ? "Processando..." : "Processar URL"}
					</button>
				</form>
			</section>

			<section className="grid two-columns content-grid">
				<div className="card">
					<h2>Lista de documentos</h2>
					<DocumentList documents={documents} emptyMessage="Nenhum documento enviado ainda." />
				</div>

				<form className="card" onSubmit={handleQuery}>
					<h2>Consulta</h2>
					<p>
						{hasDocuments
							? "Faça uma pergunta sobre os conteúdos já processados."
							: "Envie ao menos um documento para consultar."}
					</p>
					<textarea
						rows={7}
						placeholder="Ex.: Qual é o prazo para cancelamento?"
						value={question}
						onChange={(event) => setQuestion(event.target.value)}
					/>
					<button type="submit" disabled={state.queryLoading || !hasDocuments}>
						{state.queryLoading ? "Consultando..." : "Perguntar"}
					</button>
				</form>
			</section>

			<section className="card">
				<h2>Resultado</h2>
				<QueryResult result={queryResult} />
			</section>
		</main>
	);
}
