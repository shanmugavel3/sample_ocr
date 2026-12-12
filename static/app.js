const uploadForm = document.querySelector('#upload-form');
const ocr = document.querySelector('#ocr');
const status = document.querySelector('#status');
const results = document.querySelector('#results');
const pages = document.querySelector('#pages');
const download = document.querySelector('#download');
const analyzeButtons = document.querySelectorAll('#upload-form button, [data-sample]');
const fields = [
    ['item', 'Item'], ['part_number', 'Part number'], ['description', 'Description'],
    ['quantity', 'Quantity'], ['material', 'Material'],
];
let report;

function element(tag, value) {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = value;
    return node;
}

function componentTable(components) {
    const wrapper = element('div');
    wrapper.className = 'table-wrap';
    const table = element('table');
    const headings = table.createTHead().insertRow();
    for (const [, label] of fields) {
        const heading = element('th', label);
        heading.scope = 'col';
        headings.append(heading);
    }
    const body = table.createTBody();
    for (const component of components) {
        const row = body.insertRow();
        for (const [field] of fields) row.insertCell().textContent = component[field] ?? '';
    }
    wrapper.append(table);
    return wrapper;
}

function drawReport() {
    pages.replaceChildren();
    document.querySelector('#results-heading').textContent = `Results for ${report.source}`;
    for (const page of report.pages) {
        const section = element('article');
        section.append(element('h3', `Page ${page.page}`));
        const printed = page.bom_components;
        const recognized = page.ocr?.bom_components ?? [];
        if (printed.length) {
            section.append(element('p', 'PDF parts list'), componentTable(printed));
        } else if (recognized.length) {
            section.append(element('p', 'OCR parts list'), componentTable(recognized));
        } else {
            section.append(element('p', 'No parts-list rows found on this page.'));
        }
        if (page.ocr?.text.length) {
            const details = element('details');
            const lines = page.ocr.text.map(line => line.text).join('\n');
            details.append(element('summary', 'Recognized text and callouts'), element('pre', lines));
            section.append(details);
        }
        if (page.interactive_3d_annotation) {
            section.append(element('p', 'This page contains an interactive 3D annotation. OCR reads the static page view.'));
        }
        pages.append(section);
    }
    results.hidden = false;
}

async function analyze(endpoint, form) {
    form.set('ocr', ocr.checked ? 'true' : 'false');
    analyzeButtons.forEach(button => { button.disabled = true; });
    results.hidden = true;
    status.classList.remove('error');
    status.textContent = ocr.checked ? 'Reading the PDF with OCR…' : 'Reading the PDF text and tables…';
    try {
        const response = await fetch(endpoint, { method: 'POST', body: form });
        const data = await response.json();
        if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Could not analyze the PDF.');
        report = data;
        drawReport();
        const count = report.pages.length;
        status.textContent = `Analyzed ${count} ${count === 1 ? 'page' : 'pages'}.`;
    } catch (error) {
        status.classList.add('error');
        status.textContent = error.message;
    } finally {
        analyzeButtons.forEach(button => { button.disabled = false; });
    }
}

uploadForm.addEventListener('submit', event => {
    event.preventDefault();
    analyze('/api/analyze', new FormData(uploadForm));
});
document.querySelectorAll('[data-sample]').forEach(button => {
    button.addEventListener('click', () => analyze(`/api/samples/${button.dataset.sample}`, new FormData()));
});
download.addEventListener('click', () => {
    const data = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
    const link = element('a');
    link.href = URL.createObjectURL(data);
    link.download = `${report.source.replace(/\.pdf$/i, '')}-components.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});
