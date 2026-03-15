/**
 * @param {{ result: null | { answer: string, sources?: Array<{document_id: string, title: string, chunk_index: number, text: string, score: number}> } }} props
 */
export function QueryResult({ result }) {
	if (!result) {
		return (
			<p className="empty-state">
				Faça uma consulta para ver a resposta e os trechos recuperados.
			</p>
		);
	}

	return (
		<div className="query-result">
			<div className="answer-box">
				<h3>Resposta</h3>
				<p>{result.answer}</p>
			</div>

			<div>
				<h3>Trechos recuperados</h3>
				{!result.sources?.length ? (
					<p className="empty-state">Nenhum trecho relevante foi encontrado.</p>
				) : (
					<div className="sources-list">
						{result.sources.map((source) => (
							<article key={`${source.document_id}-${source.chunk_index}`} className="source-item">
								<header>
									<strong>{source.title}</strong>
									<span>Trecho #{source.chunk_index}</span>
								</header>
								<p>{source.text}</p>
								<small>Score: {source.score}</small>
							</article>
						))}
					</div>
				)}
			</div>
		</div>
	);
}
