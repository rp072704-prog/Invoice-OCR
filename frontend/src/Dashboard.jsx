import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import api from './api';
import { 
  LogOut, UploadCloud, FileText, Download, 
  Trash2, Search, CheckCircle2, AlertCircle, Clock 
} from 'lucide-react';

const formatCurrency = (amount, currency = 'USD') => {
  if (amount == null) return 'N/A';
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency || 'USD',
    }).format(amount);
  } catch (err) {
    return `$${amount}`;
  }
};

export default function Dashboard() {
  const [invoices, setInvoices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    fetchInvoices();
  }, []);

  const fetchInvoices = async () => {
    try {
      const { data } = await api.get('/invoices');
      setInvoices(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    navigate('/login');
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
    }
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) return;

    setUploading(true);
    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      await api.post('/invoices/parse', formData);
      setSelectedFile(null);
      fetchInvoices(); // Refresh list
    } catch (err) {
      alert(err.response?.data?.detail || 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const handleExport = async (format) => {
    try {
      const response = await api.get(`/invoices/export?format=${format}`, {
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `invoices_export.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      alert('Export failed');
    }
  };

  const getStatusBadgeClass = (status) => {
    switch(status) {
      case 'completed': return 'badge-success';
      case 'failed': return 'badge-danger';
      default: return 'badge-pending';
    }
  };

  return (
    <div className="container animate-fade-in">
      <nav className="navbar" style={{ borderRadius: '12px', marginBottom: '2rem' }}>
        <div className="navbar-brand">
          <FileText size={24} color="var(--accent-primary)" />
          <span>Invoice Studio</span>
        </div>
        <button onClick={handleLogout} className="btn btn-outline" style={{ border: 'none' }}>
          <LogOut size={18} /> Logout
        </button>
      </nav>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 3fr', gap: '2rem' }}>
        
        {/* Upload Sidebar */}
        <div>
          <div className="card" style={{ position: 'sticky', top: '2rem' }}>
            <h3 style={{ marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <UploadCloud size={20} /> Upload Invoice
            </h3>
            <form onSubmit={handleUpload}>
              <div 
                style={{ 
                  border: '2px dashed var(--border-color)', 
                  borderRadius: '8px',
                  padding: '2rem 1rem',
                  textAlign: 'center',
                  marginBottom: '1rem',
                  position: 'relative',
                  background: 'rgba(0,0,0,0.2)'
                }}
              >
                <input 
                  type="file" 
                  onChange={handleFileChange}
                  accept="image/*,application/pdf"
                  style={{ 
                    position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, 
                    opacity: 0, cursor: 'pointer' 
                  }} 
                />
                {!selectedFile ? (
                   <div style={{ color: 'var(--text-secondary)' }}>
                     <UploadCloud size={32} style={{ margin: '0 auto 1rem' }} />
                     <p>Drag & drop or click to select</p>
                   </div>
                ) : (
                  <div>
                    <FileText size={32} color="var(--accent-primary)" style={{ margin: '0 auto 1rem' }} />
                    <p style={{ wordBreak: 'break-all', fontSize: '0.875rem' }}>{selectedFile.name}</p>
                  </div>
                )}
              </div>
              <button 
                type="submit" 
                className="btn btn-primary" 
                style={{ width: '100%' }}
                disabled={!selectedFile || uploading}
              >
                {uploading ? 'Processing...' : 'Upload & Parse'}
              </button>
            </form>
          </div>
        </div>

        {/* Main Content */}
        <div>
          <div className="card" style={{ marginBottom: '1rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h2 style={{ fontSize: '1.25rem' }}>Your Invoices</h2>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
               <button onClick={() => handleExport('csv')} className="btn btn-outline" style={{ padding: '0.5rem 1rem', fontSize: '0.875rem' }}>
                 <Download size={16} /> CSV Export
               </button>
               <button onClick={() => handleExport('json')} className="btn btn-outline" style={{ padding: '0.5rem 1rem', fontSize: '0.875rem' }}>
                 <Download size={16} /> JSON Export
               </button>
            </div>
          </div>

          {loading ? (
             <div className="flex-center" style={{ padding: '4rem' }}>
               <div className="loader" style={{ width: '32px', height: '32px' }} />
             </div>
          ) : invoices.length === 0 ? (
             <div className="card flex-center" style={{ flexDirection: 'column', padding: '4rem', color: 'var(--text-secondary)' }}>
                <Search size={48} style={{ marginBottom: '1rem', opacity: 0.5 }} />
                <p>No invoices found. Upload one to get started.</p>
             </div>
          ) : (
             <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
               {invoices.map(invoice => (
                 <div key={invoice.id} className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '1rem 1.5rem' }}>
                   <div>
                     <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '0.5rem' }}>
                       <span style={{ fontWeight: 600 }}>{invoice.filename}</span>
                       <span className={`badge badge-success`}>
                         {invoice.provider ? invoice.provider.toUpperCase() : 'COMPLETED'}
                       </span>
                     </div>
                     <div style={{ fontSize: '0.875rem', color: 'var(--text-secondary)', display: 'flex', gap: '1.5rem' }}>
                       <span>Total: {formatCurrency(invoice.invoice?.total, invoice.invoice?.currency)}</span>
                       <span>Date: {invoice.invoice?.invoice_date || 'N/A'}</span>
                       <span>Vendor: {invoice.invoice?.vendor_name || 'N/A'}</span>
                     </div>
                   </div>
                   <div style={{ display: 'flex', gap: '0.5rem' }}>
                     {invoice.document_url && (
                        <a href={invoice.document_url} target="_blank" rel="noreferrer" className="btn btn-outline" style={{ padding: '0.5rem' }}>
                           <FileText size={16} />
                        </a>
                     )}
                   </div>
                 </div>
               ))}
             </div>
          )}
        </div>
      </div>
    </div>
  );
}
