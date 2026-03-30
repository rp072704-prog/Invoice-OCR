// Auth Guard
const token = localStorage.getItem("invoice_ocr_token");
if (!token && window.location.pathname !== "/login") {
  window.location.href = "/login";
}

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
  selectAll: document.getElementById("select-all-history"),
  bulkActions: document.getElementById("bulk-actions"),
  selectedCount: document.getElementById("selected-count"),
  bulkExportCsv: document.getElementById("bulk-export-csv"),
  bulkExportJson: document.getElementById("bulk-export-json"),
  bulkClear: document.getElementById("bulk-clear"),
};

let currentRecord = null;
let selectedIds = new Set();

// Initialization
function init() {
  if (token) {
    setupEventListeners();
    refreshHistory();
  }
}

// Global fetch wrapper with auth
async function authFetch(url, options = {}) {
  const headers = {
    ...options.headers,
    "Authorization": `Bearer ${token}`
  };
  
  const res = await fetch(url, { ...options, headers });
  if (res.status === 401) {
    localStorage.removeItem("invoice_ocr_token");
    window.location.href = "/login";
  }
  return res;
}

function setupEventListeners() {
  if (elements.form) elements.form.addEventListener("submit", handleUpload);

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

  if (elements.saveBtn) elements.saveBtn.addEventListener("click", handleSave);
  if (elements.exportJsonBtn) elements.exportJsonBtn.addEventListener("click", () => exportData("json"));
  if (elements.exportCsvBtn) elements.exportCsvBtn.addEventListener("click", () => exportData("csv"));

  // History Clicks (Delegation)
  elements.historyGrid.addEventListener("click", (e) => {
    const item = e.target.closest(".history-item");
    if (!item) return;

    // If clicking checkbox
    if (e.target.classList.contains("item-checkbox") || e.target.type === "checkbox") {
      toggleSelect(item.dataset.recordId);
      return;
    }

    // Otherwise load record
    loadRecord(item.dataset.recordId);
  });

  // Bulk Actions
  if (elements.selectAll) {
    elements.selectAll.addEventListener("change", (e) => {
      const allCheckboxes = elements.historyGrid.querySelectorAll(".item-checkbox");
      selectedIds.clear();
      if (e.target.checked) {
        allCheckboxes.forEach(cb => {
          cb.checked = true;
          selectedIds.add(cb.closest(".history-item").dataset.recordId);
        });
      } else {
        allCheckboxes.forEach(cb => cb.checked = false);
      }
      updateBulkUI();
    });
  }

  if (elements.bulkClear) {
    elements.bulkClear.onclick = () => {
      selectedIds.clear();
      elements.selectAll.checked = false;
      const allCheckboxes = elements.historyGrid.querySelectorAll(".item-checkbox");
      allCheckboxes.forEach(cb => cb.checked = false);
      updateBulkUI();
    };
  }

  elements.bulkExportCsv.onclick = () => triggerBulkExport("csv");
  elements.bulkExportJson.onclick = () => triggerBulkExport("json");

  // Logout
  const logoutBtn = document.createElement("button");
  logoutBtn.className = "primary-btn btn-sm btn-outline";
  logoutBtn.textContent = "Logout";
  logoutBtn.style.position = "fixed";
  logoutBtn.style.top = "20px";
  logoutBtn.style.right = "20px";
  logoutBtn.onclick = () => {
    localStorage.removeItem("invoice_ocr_token");
    window.location.href = "/login";
  };
  document.body.appendChild(logoutBtn);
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
    const response = await authFetch("/api/invoices/parse", {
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
    updatedData[key] = value === "" ? null : isNaN(value) ? value : parseFloat(value);
  });

  try {
    const response = await authFetch(`/api/invoices/${currentRecord.id}`, {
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
  const response = await authFetch(`/api/invoices?q=${encodeURIComponent(q)}`);
  const records = await response.json();
  renderHistory(records);
}

function toggleSelect(id) {
  if (selectedIds.has(id)) {
    selectedIds.delete(id);
  } else {
    selectedIds.add(id);
  }
  updateBulkUI();
}

function updateBulkUI() {
  const count = selectedIds.size;
  elements.selectedCount.textContent = count;
  elements.bulkActions.classList.toggle("hidden", count === 0);
  
  // Highlight items
  elements.historyGrid.querySelectorAll(".history-item").forEach(item => {
    item.classList.toggle("selected", selectedIds.has(item.dataset.recordId));
  });
}

async function triggerBulkExport(format) {
  const ids = Array.from(selectedIds);
  const query = ids.map(id => `ids=${id}`).join("&");
  const url = `/api/invoices/export?format=${format}&${query}`;

  try {
    const response = await authFetch(url);
    if (!response.ok) throw new Error("Export failed");
    
    const blob = await response.blob();
    const downloadUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = downloadUrl;
    a.download = `invoices_export_${new Date().getTime()}.${format}`;
    a.click();
  } catch (err) {
    showStatus(err.message, "error");
  }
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
  const url = record.document_url;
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
            <div class="history-item" style="margin-bottom: 8px; cursor: default; padding: 12px 20px;">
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
          ${(inv.notes || []).concat(record.warnings || []).map(n => `<li>${escapeHtml(n)}</li>`).join('')}
        </ul>
      </div>
    </form>
  `;
  elements.dataEditor.innerHTML = html;
}

async function loadRecord(id) {
  try {
    const response = await authFetch(`/api/invoices/${id}`);
    const record = await response.json();
    currentRecord = record;
    displayRecord(record);
  } catch (err) {
    showStatus("Error loading record", "error");
  }
}

async function refreshHistory() {
  try {
    const response = await authFetch("/api/invoices");
    const records = await response.json();
    renderHistory(records);
    elements.statCount.textContent = records.length;
  } catch (err) {}
}

function renderHistory(records) {
  if (!records || !records.length) {
    elements.historyGrid.innerHTML = '<div class="history-empty"><p>No records found.</p></div>';
    return;
  }

  elements.historyGrid.innerHTML = records.map(r => `
    <div class="history-item ${selectedIds.has(r.id) ? 'selected' : ''}" data-record-id="${r.id}">
      <input type="checkbox" class="item-checkbox" ${selectedIds.has(r.id) ? 'checked' : ''} />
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
  if (!text) return "";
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
    const inv = currentRecord.invoice;
    const headers = ["Field", "Value"];
    const rows = [
      ["Vendor Name", inv.vendor_name],
      ["Invoice #", inv.invoice_number],
      ["Total", inv.total],
      ["Date", inv.invoice_date]
    ];
    content = [headers, ...rows].map(r => r.join(",")).join("\n");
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
