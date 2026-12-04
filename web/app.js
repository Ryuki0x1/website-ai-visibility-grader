const form = document.querySelector('#audit-form');
const input = document.querySelector('#url');
const sample = document.querySelector('#sample');
const submit = document.querySelector('#submit');
const message = document.querySelector('#message');
const results = document.querySelector('#results');
let inFlight = false;

function element(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined) item.textContent = text;
  return item;
}

function showReport(report, sampleMode, moveFocus) {
  document.querySelector('#result-url').textContent = (sampleMode ? 'Fictional example · ' : '') + report.url + ' · HTTP ' + report.status_code;
  const findings = document.querySelector('#findings');
  const crawlers = document.querySelector('#crawlers');
  findings.replaceChildren();
  crawlers.replaceChildren();
  for (const item of report.findings) {
    const row = element('article', 'finding');
    const head = element('div', 'finding-head');
    head.append(element('h4', '', item.label), element('span', 'badge ' + item.status, item.status === 'observed' ? 'Observed' : 'Review'));
    row.append(head, element('p', 'evidence', item.evidence), element('p', 'guidance', item.guidance));
    findings.append(row);
  }
  for (const item of report.crawlers) {
    const row = element('div', 'crawler-row');
    const name = element('div', 'crawler-name');
    name.append(element('strong', '', item.agent), element('span', '', item.purpose), element('span', '', item.evidence));
    row.append(name, element('span', 'crawler-state ' + item.decision, item.decision));
    crawlers.append(row);
  }
  const count = report.findings.filter(item => item.status === 'review').length;
  document.querySelector('#summary').textContent = `${count} ${count === 1 ? 'item' : 'items'} to review`;
  results.hidden = false;
  message.textContent = sampleMode ? 'Showing fictional example data.' : 'Your report is ready.';
  if (moveFocus) {
    results.tabIndex = -1;
    results.focus({preventScroll: true});
    results.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth', block: 'start'});
  }
}

async function run(url, options, sampleMode) {
  if (inFlight) return;
  inFlight = true;
  const trigger = sampleMode ? sample : submit;
  const initialFocus = document.activeElement;
  submit?.setAttribute('aria-disabled', 'true');
  sample.setAttribute('aria-disabled', 'true');
  message.textContent = sampleMode ? 'Loading example…' : 'Checking the website…';
  try {
    const response = await fetch(url, options);
    let data;
    try { data = await response.json(); } catch { throw new Error('The request failed. Please try again.'); }
    if (!response.ok) throw new Error(typeof data.error === 'string' ? data.error : 'The request failed. Please try again.');
    showReport(data, sampleMode, document.activeElement === trigger || (!sampleMode && document.activeElement === input) || (initialFocus === document.body && document.activeElement === document.body && document.hasFocus()));
  } catch (error) {
    results.hidden = true;
    message.textContent = error instanceof TypeError ? 'The request failed. Please try again.' : (error.message || 'The request failed. Please try again.');
    if (!sampleMode && document.activeElement === trigger) input.focus();
  } finally {
    inFlight = false;
    submit?.removeAttribute('aria-disabled');
    sample.removeAttribute('aria-disabled');
  }
}

form?.addEventListener('submit', (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;
  run('/api/audit', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({url: input.value.trim()})}, false);
});
sample.addEventListener('click', () => run(document.body.dataset.demo === 'sample' ? './sample.json' : '/api/sample', {}, true));
