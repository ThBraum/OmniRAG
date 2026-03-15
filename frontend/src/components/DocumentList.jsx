/**
 * @param {{ documents: Array<{id: string, title: string, source_name: string, source_type: string, status: string, chunk_count: number}>, emptyMessage: string }} props
 */
export function DocumentList({ documents, emptyMessage }) {
	if (!documents.length) {
		return <p className="empty-state">{emptyMessage}</p>;
	}

	return (
		<div className="document-list">
			{documents.map((document) => (
				<article key={document.id} className="document-item">
					<div>
						<h3>{document.title}</h3>
						<p>{document.source_name}</p>
					</div>
					<div className="document-meta">
						<span>{document.source_type}</span>
						<span>{document.status}</span>
						<span>{document.chunk_count} chunks</span>
					</div>
				</article>
			))}
		</div>
	);
}
