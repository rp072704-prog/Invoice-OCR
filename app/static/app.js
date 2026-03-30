// Selectors
const elements = {
  form: document.getElementById("upload-form"),
  fileInput: document.getElementById("file-input"),
  dropzone: document.getElementById("dropzone"),
  status: document.getElementById("status"),
  historyGrid: document.getElementById("history-grid"),
  historySearch: document.getElementById("history-search"),
  docViewer: document.getElementById("doc-viewer"),
  dataEditor: document.getElementById("data-editor"),
  loadingOverlay: document.getElementById("loading-overlay"),
  saveBtn: document.getElementById("save-btn"),
  exportJsonBtn: document.getElementById("export-json-btn"),
  exportCsvBtn: document.getElementById("export-csv-btn"),
  activeFilename: document.getElementById("active-filename"),
  statCount: document.getElementById("stat-count"),
};

let currentRecord = null;

// Initialization
function init() {
  setupEventListeners();
}

function setupEventListeners() {
  if (elements.form) {
    elements.form.addEventListener("submit", handleUpload);
  }

  if (elements.dropzone) {
    elements.dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      elements.dropzone.classList.add("dragover");
    });
    elements.dropzone.addEventListener("dragleave", () => {
      elements.dropzone.classList.remove("dragover");
    });
    elements.dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      elements.dropzone.classList.remove("dragover");
      if (e.dataTransfer.files.length) {
        elements.fileInput.files = e.dataTransfer.files;
      }
    });
  }

  if (elements.historySearch) {
    elements.historySearch.addEventListener("input", debounce(handleSearch, 300));
  }

  if (elements.saveBtn) {
    elements.saveBtn.addEventListener("click", handleSave);
  }

  if (elements.exportJsonBtn) elements.exportJsonBtn.addEventListener("click", () => exportData("json"));
  if (elements.exportCsvBtn) elements.exportCsvBtn.addEventListener("click", () => exportData("csv"));

  // Delegated history item clicks
  elements.historyGrid.addEventListener("click", (e) => {
    const item = e.target.closest(".history-item");
    if (item) {
      loadRecord(item.dataset.recordId);
    }
  });
}

// Handlers
async function handleUpload(e) {
  e.preventDefault();
  if (!elements.fileInput.files.length) {
    return showStatus("Please select a file first.", "error");
  }

  const formData = new FormData();
  formData.append("file", elements.fileInput.files[0]);

  setLoading(true);
  try {
    const response = await fetch("/api/invoices/parse", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Upload failed");
    
    currentRecord = data.record;
    displayRecord(currentRecord);
    refreshHistory();
    showStatus("Invoice parsed successfully!", "success");
  } catch (err) {
    showStatus(err.message, "error");
  } finally {
    setLoading(false);
  }
}

async function handleSave() {
  if (!currentRecord) return;

  const formData = new FormData(document.getElementById("invoice-edit-form"));
  const updatedData = {};
  formData.forEach((value, key) => {
    if (key.includes('.')) {
        // Handle nested or list if needed, but keeping it simple for now
        return;
    }
    updatedData[key] = value === "" ? null : isNaN(value) ? value : parseFloat(value);
  });

  try {
    const response = await fetch(`/api/invoices/${currentRecord.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(updatedData),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Save failed");
    
    currentRecord = data;
    showStatus("Record updated successfully", "success");
    refreshHistory();
  } catch (err) {
    showStatus(err.message, "error");
  }
}

async function handleSearch() {
  const q = elements.historySearch.value;
  const response = await fetch(`/api/invoices?q=${encodeURIComponent(q)}`);
  const records = await response.json();
  renderHistory(records);
}

// UI Functions
function displayRecord(record) {
  elements.activeFilename.textContent = record.filename;
  renderViewer(record);
  renderEditor(record);
  
  elements.saveBtn.classList.remove("hidden");
  elements.exportJsonBtn.classList.remove("hidden");
  elements.exportCsvBtn.classList.remove("hidden");
}

function renderViewer(record) {
  const url = `/docs/${record.stored_name}`;
  elements.docViewer.innerHTML = "";
  
  if (record.content_type.includes("pdf")) {
    const iframe = document.createElement("iframe");
    iframe.src = url;
    elements.docViewer.appendChild(iframe);
  } else if (record.content_type.includes("image")) {
    const img = document.createElement("img");
    img.src = url;
    elements.docViewer.appendChild(img);
  } else {
    elements.docViewer.innerHTML = `<div class="doc-empty"><p>Preview not available for ${record.content_type}</p></div>`;
  }
}

function renderEditor(record) {
  const inv = record.invoice;
  const fields = [
    { label: "Vendor Name", name: "vendor_name", value: inv.vendor_name },
    { label: "Invoice #", name: "invoice_number", value: inv.invoice_number },
    { label: "Invoice Date", name: "invoice_date", value: inv.invoice_date, type: "date" },
    { label: "Due Date", name: "due_date", value: inv.due_date, type: "date" },
    { label: "Total Amount", name: "total", value: inv.total, type: "number" },
    { label: "Currency", name: "currency", value: inv.currency },
    { label: "Tax", name: "tax", value: inv.tax, type: "number" },
    { label: "Balance Due", name: "balance_due", value: inv.balance_due, type: "number" },
  ];

  let html = `
    <form id="invoice-edit-form">
      <div class="field-group">
        <h3>Primary Details</h3>
        <div class="grid-fields">
          ${fields.map(f => `
            <div class="field">
              <label>${f.label}</label>
              <input type="${f.type || 'text'}" name="${f.name}" value="${f.value || ''}" step="any">
            </div>
          `).join('')}
        </div>
      </div>
      
      <div class="field-group">
        <h3>Line Items</h3>
        <div class="list-editor">
          ${inv.line_items.map((item, idx) => `
            <div class="history-item" style="margin-bottom: 8px; cursor: default;">
              <strong>${escapeHtml(item.description)}</strong>
              <div class="meta">
                <span>Qty: ${item.quantity || 1}</span>
                <span>Price: ${item.unit_price || 0}</span>
                <span>Total: ${item.amount || 0}</span>
              </div>
            </div>
          `).join('')}
        </div>
      </div>

      <div class="field-group">
        <h3>Internal Notes</h3>
        <ul style="font-size: 0.85rem; color: var(--muted); padding-left: 1.2rem;">
          ${[...inv.notes, ...record.warnings].map(n => `<li>${escapeHtml(n)}</li>`).join('')}
        </ul>
      </div>
    </form>
  `;
  elements.dataEditor.innerHTML = html;
}

async function loadRecord(id) {
  try {
    const response = await fetch(`/api/invoices/${id}`);
    const record = await response.json();
    currentRecord = record;
    displayRecord(record);
  } catch (err) {
    showStatus("Error loading record", "error");
  }
}

async function refreshHistory() {
  const response = await fetch("/api/invoices");
  const records = await response.json();
  renderHistory(records);
  elements.statCount.textContent = records.length;
}

function renderHistory(records) {
  if (!records.length) {
    elements.historyGrid.innerHTML = '<div class="history-empty"><p>No records found.</p></div>';
    return;
  }

  elements.historyGrid.innerHTML = records.map(r => `
    <div class="history-item" data-record-id="${r.id}">
      <h4>${escapeHtml(r.filename)}</h4>
      <div class="meta">
        <span class="provider">${escapeHtml(r.provider)}</span>
        <span class="date">${new Date(r.created_at).toLocaleDateString()}</span>
      </div>
    </div>
  `).join('');
}

// Helpers
function setLoading(isLoading) {
  elements.loadingOverlay.classList.toggle("active", isLoading);
}

function showStatus(msg, type) {
  elements.status.textContent = msg;
  elements.status.className = `status ${type}`;
  setTimeout(() => elements.status.textContent = "", 5000);
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

function debounce(func, wait) {
  let timeout;
  return function executedFunction(...args) {
    const later = () => {
      clearTimeout(timeout);
      func(...args);
    };
    clearTimeout(timeout);
    timeout = setTimeout(later, wait);
  };
}

function exportData(format) {
  if (!currentRecord) return;
  
  let content, type, filename;
  
  if (format === 'json') {
    content = JSON.stringify(currentRecord, null, 2);
    type = 'application/json';
    filename = `${currentRecord.filename}.json`;
  } else {
    // Basic CSV
    const inv = currentRecord.invoice;
    const rows = [
      ["Field", "Value"],
      ["Vendor Name", inv.vendor_name],
      ["Invoice #", inv.invoice_number],
      ["Total", inv.total],
      ["Date", inv.invoice_date]
    ];
    content = rows.map(r => r.join(",")).join("\n");
    type = 'text/csv';
    filename = `${currentRecord.filename}.csv`;
  }

  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
}

// Start
init();
