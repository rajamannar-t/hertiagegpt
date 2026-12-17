import React from 'react';
import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { externalUrl } from './api.js';
import { citationNumbers } from './conversations.js';

const STATUS_LABEL = {
  no_context: 'No matching sources', insufficient_evidence: 'Insufficient evidence',
  query_resolution_error: 'Could not resolve question', llm_error: 'AI generation failed',
  citation_error: 'Citation validation failed', language_error: 'Language generation failed',
};

function CitationLink({ href, children, prefix }) {
  if (typeof href === 'string' && href.startsWith('#' + prefix + '-source-') &&
      /^\d+$/.test(href.slice(('#' + prefix + '-source-').length))) {
    return <a className="citation-link" href={href} onClick={event => {
      const detail = document.getElementById(href.slice(1));
      if (!detail) return;
      event.preventDefault();
      detail.open = true;
      detail.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      detail.querySelector('summary')?.focus({ preventScroll: true });
    }}>{children}</a>;
  }
  const url = externalUrl(href);
  return url ? <a href={url} target="_blank" rel="noopener noreferrer">{children}</a> : <span>{children}</span>;
}

function markdownWithCitations(answer, prefix, numbers) {
  // Preserve the generated answer. Link only explicit bracketed single citations.
  return answer.replace(/\[(source\s*#?\s*(\d+))\](?!\()/gi, (match, label, number) =>
    numbers.has(Number(number)) ? '[' + label + '](#' + prefix + '-source-' + Number(number) + ')' : match);
}

function SourceCard({ source, cited, prefix }) {
  const url = externalUrl(source.sourceUrl);
  const facts = [
    ['Publisher', source.sourcePublisher], ['Location in source', source.sourceLocator],
    ['Date', source.sourceDate], ['Last verified', source.lastVerified],
    ['Historical period', source.historyPeriod], ['Category', source.category],
    ['District', source.district], ['Reported district', source.districtAsReported],
    ['Locality', source.locality], ['Page', source.pageNumber], ['File', source.sourceFile],
    ['Record', source.recordId], ['Chunk', source.chunkId],
  ].filter(([, value]) => value !== null && value !== undefined && value !== '');
  return <details className={'source-card' + (cited ? ' source-cited' : '')} id={prefix + '-source-' + source.sourceNumber}>
    <summary>
      <span className="source-number">{source.sourceNumber}</span>
      <span className="source-main">
        <strong>{source.title}</strong>
        <small>{source.sourcePublisher || source.sourceFile || 'Knowledge base'}{source.district ? ' · ' + source.district : ''}</small>
      </span>
      <span className={'source-kind' + (cited ? ' cited' : '')}>{cited ? 'Cited' : 'Retrieved'}</span>
      <span className="caret" aria-hidden="true">⌄</span>
    </summary>
    <div className="source-detail">
      <p className="evidence-text">{source.excerpt}</p>
      <dl>{facts.map(([key, value]) => <React.Fragment key={key}><dt>{key}</dt><dd>{value}</dd></React.Fragment>)}</dl>
      {source.reuseNote && <p className="subtle">{source.reuseNote}</p>}
      {url && <a className="source-link" href={url} target="_blank" rel="noopener noreferrer">Open original source →</a>}
    </div>
  </details>;
}

function MarkerList({ markers }) {
  const valid = markers.filter(marker => marker &&
    Number.isFinite(marker.latitude) && Math.abs(marker.latitude) <= 90 &&
    Number.isFinite(marker.longitude) && Math.abs(marker.longitude) <= 180);
  if (!valid.length) return null;
  return <div className="marker-list"><h3>Places mentioned</h3>
    {valid.map((marker, i) => <a key={i} href={'https://www.google.com/maps/search/?api=1&query=' +
      encodeURIComponent(marker.latitude + ',' + marker.longitude)} target="_blank" rel="noopener noreferrer">
      {marker.title || 'Location'} {marker.district && <small>· {marker.district}</small>} →
    </a>)}
  </div>;
}

export default function Answer({ turn }) {
  const { result } = turn;
  const prefix = 'turn-' + turn.id;
  const cited = citationNumbers(result.answer);
  const sourceNumbers = new Set(result.sources.map(source => source.sourceNumber));
  const ordered = [...result.sources].sort((a, b) =>
    Number(cited.has(b.sourceNumber)) - Number(cited.has(a.sourceNumber)) || a.sourceNumber - b.sourceNumber);
  return <article className="answer" aria-label="HeritageGPT answer">
    <div className="answer-heading">
      <div className="answer-avatar" aria-hidden="true">H</div>
      <div><strong>HeritageGPT</strong><small>{result.answerLanguage === 'telugu' ? 'తెలుగు' : 'English'}</small></div>
      {result.status !== 'success' && <span className="answer-status">{STATUS_LABEL[result.status] || result.status}</span>}
    </div>
    <div className="answer-content" lang={result.answerLanguage === 'telugu' ? 'te' : 'en'}>
      <Markdown remarkPlugins={[remarkGfm]} skipHtml
        components={{
          a: ({ href, children }) => <CitationLink href={href} prefix={prefix}>{children}</CitationLink>,
          img: ({ alt }) => alt ? <span>{alt}</span> : null,
          table: ({ children }) => <div className="table-scroll"><table>{children}</table></div>,
        }}>{markdownWithCitations(result.answer, prefix, sourceNumbers)}</Markdown>
    </div>
    {ordered.length > 0 && <section className="sources" aria-label="Retrieved evidence">
      <div className="source-section-header"><h3>Sources</h3><span>{cited.size} cited · {ordered.length} retrieved</span></div>
      <div className="source-list">{ordered.map(source => <SourceCard key={source.sourceNumber}
        source={source} cited={cited.has(source.sourceNumber)} prefix={prefix} />)}</div>
    </section>}
    <MarkerList markers={result.mapMarkers} />
    <details className="response-info"><summary>Response details</summary>
      <dl>
        <dt>Search query</dt><dd>{result.retrievalQuery || 'Not resolved'}</dd>
        <dt>Status</dt><dd>{result.status}</dd>
        <dt>Retrieved</dt><dd>{result.retrievedCount}</dd>
        <dt>Generation attempts</dt><dd>{result.generationAttempts ?? '—'}</dd>
        <dt>Query resolution attempts</dt><dd>{result.queryResolutionAttempts ?? '—'}</dd>
        <dt>Request ID</dt><dd>{result.requestId}</dd>
      </dl>
    </details>
  </article>;
}
