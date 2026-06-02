import React, { useState, useRef, useEffect } from 'react';
import { 
  Send, 
  Database, 
  FileText, 
  CheckCircle, 
  Sparkles, 
  MessageSquare, 
  Table2, 
  Code,
  Loader2,
  AlertCircle,
  RefreshCw,
  Upload,
  X,
  Plus,
  ChevronRight
} from 'lucide-react';

interface ChatMessage {
  role: 'user' | 'bot';
  content: string;
  timestamp?: Date;
}

interface TableRow {
  [key: string]: any;
}

interface DataSource {
  name: string;
  status: 'active' | 'inactive';
  records: string;
  file?: File | null;
  isExternal?: boolean;
  tableName?: string;
}

interface TableInfo {
  name: string;
  columns: string[];
  row_count: number;
}

export default function Dashboard() {
  const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const [message, setMessage] = useState('');
  const [chatLog, setChatLog] = useState<ChatMessage[]>([
    { 
      role: 'bot', 
      content: 'Hello! Main aapka AI assistant hoon. Aap mujhse database ke baare mein kuch bhi puch sakte hain.',
      timestamp: new Date()
    }
  ]);
  const [sqlQuery, setSqlQuery] = useState('-- Generated SQL will appear here');
  const [tableData, setTableData] = useState<TableRow[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadStatus, setUploadStatus] = useState<'idle' | 'uploading' | 'success' | 'error'>('idle');
  const [uploadMessage, setUploadMessage] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);

  // Dynamic data sources with individual file inputs (populated dynamically on load)
  const [dataSources, setDataSources] = useState<DataSource[]>([]);

  const [tables, setTables] = useState<TableInfo[]>([]);
  const [isReloading, setIsReloading] = useState(false);
  const fileInputRefs = useRef<{ [key: string]: HTMLInputElement | null }>({});

  // Example queries
  const exampleQueries = [
    { label: '📊 Show all complaints', query: 'Show all complaints' },
    { label: '⏳ Show pending complaints', query: 'Show pending complaints' },
    { label: '🏆 Top districts by complaints', query: 'Count complaints by district name' },
    { label: '📈 Complaint status breakdown', query: 'Show complaint status count' }
  ];

  const scrollToBottom = () => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [chatLog]);

  // Fetch tables on mount
  useEffect(() => {
    fetchTables();
  }, []);

  const fetchTables = async () => {
    try {
      const response = await fetch(`${API_URL}/api/tables`);
      const data = await response.json();
      setTables(data.tables || []);
      
      // Core internal datasets with default metadata
      const coreSources = [
        { name: 'complaints.csv', status: 'inactive' as const, records: '0', file: null, isExternal: false, tableName: 'complaints' },
        { name: 'districts.csv', status: 'inactive' as const, records: '0', file: null, isExternal: false, tableName: 'districts' },
        { name: 'offices.csv', status: 'inactive' as const, records: '0', file: null, isExternal: false, tableName: 'offices' },
        { name: 'police-stations.csv', status: 'inactive' as const, records: '0', file: null, isExternal: false, tableName: 'police_stations' }
      ];
      
      // Map active state and record counts to internal core sources
      const updatedCore = coreSources.map(source => {
        const dbTable = data.tables.find((t: TableInfo) => 
          t.name === source.tableName || 
          (source.tableName === 'police_stations' && (t.name === 'police_stations' || t.name === 'police-stations'))
        );
        if (dbTable) {
          return {
            ...source,
            status: 'active' as const,
            records: dbTable.row_count.toLocaleString()
          };
        }
        return source;
      });
      
      // Aggregate external tables (those prefixed with "external_")
      const externalSources = (data.tables || [])
        .filter((t: TableInfo) => t.name.startsWith('external_'))
        .map((t: TableInfo) => ({
          name: `${t.name.replace('external_', '')}.csv`,
          status: 'active' as const,
          records: t.row_count.toLocaleString(),
          file: null,
          isExternal: true,
          tableName: t.name
        }));
        
      setDataSources([...updatedCore, ...externalSources]);
    } catch (err) {
      console.error('Error fetching tables:', err);
    }
  };

  const handleSend = async (queryText?: string) => {
    const msg = queryText || message;
    if (!msg.trim()) return;

    const userMessage: ChatMessage = { 
      role: 'user', 
      content: msg,
      timestamp: new Date()
    };
    
    setChatLog(prev => [...prev, userMessage]);
    if (!queryText) setMessage('');
    setIsLoading(true);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: msg }),
      });
      
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();

      const botMessage: ChatMessage = { 
        role: 'bot', 
        content: data.bot_reply,
        timestamp: new Date()
      };
      
      setChatLog(prev => [...prev, botMessage]);
      setSqlQuery(data.generated_sql || '-- No SQL generated');
      setTableData(data.table_data || []);
    } catch (err) {
      console.error("Error connecting to backend", err);
      setError("Connection error. Please check if the backend server is running.");
      
      const errorMessage: ChatMessage = {
        role: 'bot',
        content: 'Sorry, there was an error connecting to the server. Please try again.',
        timestamp: new Date()
      };
      setChatLog(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const formatTime = (date?: Date) => {
    if (!date) return '';
    return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
  };

  const handleExternalUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    // Validate file type
    if (!file.name.endsWith('.csv')) {
      setUploadStatus('error');
      setUploadMessage('Please upload a CSV file only.');
      return;
    }

    setUploadStatus('uploading');
    setUploadMessage('Uploading external file...');

    const formData = new FormData();
    formData.append('file', file);
    formData.append('is_external', 'true');

    try {
      const response = await fetch(`${API_URL}/api/upload`, {
        method: 'POST',
        body: formData,
      });

      const data = await response.json();

      if (response.ok && data.success) {
        setUploadStatus('success');
        setUploadMessage(`External file uploaded successfully! ${data.rows} rows added to ${data.table_name} table.`);
        
        // Refresh data sources
        fetchTables();
      } else {
        setUploadStatus('error');
        setUploadMessage(data.detail || 'Upload failed. Please try again.');
      }
    } catch (err) {
      console.error('Upload error:', err);
      setUploadStatus('error');
      setUploadMessage('Error connecting to server. Please check if backend is running.');
    } finally {
      // Reset file input
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      // Clear message after 5 seconds
      setTimeout(() => {
        setUploadStatus('idle');
        setUploadMessage('');
      }, 5000);
    }
  };

  const triggerFileInput = () => {
    fileInputRef.current?.click();
  };

  // Handle per-data-source file upload
  const handleDataSourceFileUpload = async (
    dataSourceName: string, 
    tableName: string, 
    isExternal: boolean, 
    event: React.ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];
    if (!file) return;

    // Update the data source with the file
    setDataSources(prev => prev.map(ds => 
      ds.name === dataSourceName ? { ...ds, file } : ds
    ));

    // Upload the file
    setUploadStatus('uploading');
    setUploadMessage(`Uploading ${file.name}...`);

    const formData = new FormData();
    formData.append('file', file);
    formData.append('is_external', isExternal ? 'true' : 'false');
    if (tableName) {
      formData.append('replace_table', tableName);
    }

    try {
      const response = await fetch(`${API_URL}/api/upload`, {
        method: 'POST',
        body: formData,
      });

      const data = await response.json();

      if (response.ok && data.success) {
        setUploadStatus('success');
        setUploadMessage(`✅ ${file.name}: ${data.rows} rows added to ${data.table_name} table.`);
        fetchTables();
      } else {
        setUploadStatus('error');
        setUploadMessage(data.detail || 'Upload failed.');
      }
    } catch (err) {
      console.error('Upload error:', err);
      setUploadStatus('error');
      setUploadMessage('Error connecting to server.');
    } finally {
      if (fileInputRefs.current[dataSourceName]) {
        fileInputRefs.current[dataSourceName]!.value = '';
      }
      setTimeout(() => {
        setUploadStatus('idle');
        setUploadMessage('');
      }, 5000);
    }
  };

  const triggerDataSourceFileInput = (dataSourceName: string) => {
    fileInputRefs.current[dataSourceName]?.click();
  };

  // Reload database with all files
  const handleReload = async () => {
    setIsReloading(true);
    try {
      for (const ds of dataSources) {
        if (ds.file) {
          const formData = new FormData();
          formData.append('file', ds.file);
          await fetch(`${API_URL}/api/upload`, {
            method: 'POST',
            body: formData,
          });
        }
      }
      await fetchTables();
      
      const sysMessage: ChatMessage = {
        role: 'bot',
        content: '🔄 Database reloaded with latest data files!',
        timestamp: new Date()
      };
      setChatLog(prev => [...prev, sysMessage]);
    } catch (err) {
      console.error('Reload error:', err);
    } finally {
      setIsReloading(false);
    }
  };

  const totalRecords = dataSources.reduce((sum, src) => {
    const cleanRecords = parseInt(src.records.replace(/,/g, ''), 10);
    return sum + (isNaN(cleanRecords) ? 0 : cleanRecords);
  }, 0);

  return (
    <div className="min-h-screen" style={{ background: 'linear-gradient(135deg, #0f172a 0%, #0f172a 50%, #1e293b 100%)' }}>
      {/* Header */}
      <header className="border-b border-slate-700/50 sticky top-0 z-50" style={{ backgroundColor: 'rgba(15, 23, 42, 0.8)', backdropFilter: 'blur(24px)' }}>
        <div className="px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl flex items-center justify-center shadow-lg" style={{ background: 'linear-gradient(135deg, #3b82f6, #2563eb)', boxShadow: '0 0 20px rgba(59, 130, 246, 0.25)' }}>
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-50">AI Data Assistant</h1>
              <p className="text-xs text-slate-400">Natural Language to SQL Query Engine</p>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-full" style={{ backgroundColor: 'rgba(16, 185, 129, 0.1)', border: '1px solid rgba(16, 185, 129, 0.2)' }}>
              <div className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse" />
              <span className="text-xs text-emerald-400 font-medium">System Online</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="p-6">
        <div className="grid grid-cols-12 gap-6 h-[calc(100vh-140px)]">
          
          {/* Left Panel - Data Sources */}
          <div className="col-span-3 flex flex-col">
            <div className="glass-card p-5 h-full flex flex-col">
              {/* Upload Status Alerts */}
              {uploadStatus !== 'idle' && (
                <div className="mb-4">
                  <div className={`flex items-center gap-2 px-3 py-2 rounded-xl text-xs ${
                    uploadStatus === 'uploading'
                      ? 'bg-blue-500/10 text-blue-400 border border-blue-500/20'
                      : uploadStatus === 'success'
                      ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                      : 'bg-red-500/10 text-red-400 border border-red-500/20'
                  }`}>
                    {uploadStatus === 'uploading' ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : uploadStatus === 'success' ? (
                      <CheckCircle className="w-3.5 h-3.5" />
                    ) : (
                      <AlertCircle className="w-3.5 h-3.5" />
                    )}
                    <span className="flex-1 font-medium">{uploadMessage}</span>
                    {uploadStatus !== 'uploading' && (
                      <button 
                        onClick={() => { setUploadStatus('idle'); setUploadMessage(''); }}
                        className="hover:opacity-70 transition-opacity"
                      >
                        <X className="w-3 h-3" />
                      </button>
                    )}
                  </div>
                </div>
              )}

              <div className="section-header">
                <div className="w-8 h-8 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'rgba(59, 130, 246, 0.2)' }}>
                  <Database className="w-4 h-4" style={{ color: '#60a5fa' }} />
                </div>
                <span className="text-base font-semibold text-slate-100">Data Sources</span>
              </div>
              
              <div className="space-y-3 flex-1 overflow-y-auto">
                {dataSources.map((source, index) => (
                  <div 
                    key={source.name}
                    className="group p-4 rounded-xl border transition-all duration-200 cursor-pointer animate-fade-in"
                    style={{ 
                      backgroundColor: 'rgba(30, 41, 59, 0.3)', 
                      borderColor: 'rgba(51, 65, 85, 0.5)',
                      animationDelay: `${index * 100}ms`
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.borderColor = 'rgba(59, 130, 246, 0.3)';
                      e.currentTarget.style.backgroundColor = 'rgba(30, 41, 59, 0.5)';
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.borderColor = 'rgba(51, 65, 85, 0.5)';
                      e.currentTarget.style.backgroundColor = 'rgba(30, 41, 59, 0.3)';
                    }}
                  >
                    <div className="flex items-start justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <FileText className="w-4 h-4 text-slate-400 group-hover:text-blue-400 transition-colors" />
                        <span className="text-sm font-medium text-slate-200">{source.name}</span>
                      </div>
                      <span className={`badge ${source.isExternal ? 'bg-purple-500/10 text-purple-400 border border-purple-500/20' : 'badge-success'} text-xs flex items-center`}>
                        <CheckCircle className="w-3.5 h-3.5 mr-1 inline-block align-text-bottom" />
                        {source.isExternal ? 'External' : 'Active'}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 pl-6 mb-2">{source.records} records</p>
                    
                    {/* Per-data-source file upload */}
                    <div className="pl-6">
                      <input
                        ref={el => { fileInputRefs.current[source.name] = el; }}
                        type="file"
                        accept=".csv"
                        onChange={(e) => handleDataSourceFileUpload(source.name, source.tableName || '', !!source.isExternal, e)}
                        className="hidden"
                      />
                      <button
                        onClick={() => triggerDataSourceFileInput(source.name)}
                        className="flex items-center gap-1 text-xs px-2 py-1 rounded-lg transition-colors"
                        style={{ 
                          backgroundColor: 'rgba(59, 130, 246, 0.1)',
                          color: '#60a5fa',
                          border: '1px solid rgba(59, 130, 246, 0.2)'
                        }}
                      >
                        <Upload className="w-3 h-3" />
                        Replace CSV
                      </button>
                      {source.file && (
                        <span className="text-[10px] text-emerald-400 ml-2">
                          ✓ {source.file.name}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {/* Upload External Data Button */}
              <div className="mt-4">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".csv"
                  onChange={handleExternalUpload}
                  className="hidden"
                />
                <button
                  onClick={triggerFileInput}
                  disabled={uploadStatus === 'uploading'}
                  className="w-full flex items-center justify-center gap-2 px-4 py-3 rounded-xl border-2 border-dashed transition-all duration-200 shadow-md"
                  style={{
                    backgroundColor: uploadStatus === 'uploading' ? 'rgba(59, 130, 246, 0.1)' : 'rgba(30, 41, 59, 0.3)',
                    borderColor: uploadStatus === 'uploading' ? 'rgba(59, 130, 246, 0.5)' : 'rgba(51, 65, 85, 0.5)',
                    color: uploadStatus === 'uploading' ? '#60a5fa' : '#94a3b8',
                  }}
                  onMouseEnter={(e) => {
                    if (uploadStatus !== 'uploading') {
                      e.currentTarget.style.borderColor = 'rgba(59, 130, 246, 0.6)';
                      e.currentTarget.style.color = '#3b82f6';
                      e.currentTarget.style.backgroundColor = 'rgba(59, 130, 246, 0.05)';
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (uploadStatus !== 'uploading') {
                      e.currentTarget.style.borderColor = 'rgba(51, 65, 85, 0.5)';
                      e.currentTarget.style.color = '#94a3b8';
                      e.currentTarget.style.backgroundColor = 'rgba(30, 41, 59, 0.3)';
                    }
                  }}
                >
                  {uploadStatus === 'uploading' ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span className="text-sm font-medium">Uploading External Data...</span>
                    </>
                  ) : (
                    <>
                      <Plus className="w-4 h-4" />
                      <span className="text-sm font-medium">Upload External Data</span>
                    </>
                  )}
                </button>
              </div>

              <div className="mt-4 pt-4 border-t border-slate-700/50">
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span>Total Tables</span>
                  <span className="text-slate-300 font-medium">{dataSources.length}</span>
                </div>
                <div className="flex items-center justify-between text-xs text-slate-500 mt-2">
                  <span>Total Records</span>
                  <span className="text-slate-300 font-medium">{totalRecords.toLocaleString()}</span>
                </div>
              </div>
            </div>
          </div>

          {/* Middle Panel - Chat Interface */}
          <div className="col-span-4 flex flex-col">
            <div className="glass-card flex flex-col h-full">
              <div className="p-5 border-b border-slate-700/50">
                <div className="section-header mb-0">
                  <div className="w-8 h-8 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'rgba(168, 85, 247, 0.2)' }}>
                    <MessageSquare className="w-4 h-4" style={{ color: '#c084fc' }} />
                  </div>
                  <span className="text-base font-semibold text-slate-100">Chat Interface</span>
                </div>
              </div>

              {/* Chat Messages */}
              <div className="flex-1 overflow-y-auto p-5 space-y-4">
                {chatLog.map((chat, index) => (
                  <div 
                    key={index}
                    className={`flex ${chat.role === 'user' ? 'justify-end' : 'justify-start'} animate-slide-up`}
                    style={{ animationDelay: `${index * 50}ms` }}
                  >
                    <div className={`max-w-[85%] ${chat.role === 'user' ? 'order-1' : 'order-2'}`}>
                      <div className={`flex items-end gap-2 ${chat.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}>
                        <div className="w-8 h-8 rounded-lg flex-shrink-0 flex items-center justify-center"
                          style={chat.role === 'user' 
                            ? { background: 'linear-gradient(135deg, #a855f7, #9333ea)' }
                            : { background: 'linear-gradient(135deg, #3b82f6, #2563eb)' }
                          }
                        >
                          {chat.role === 'user' ? (
                            <span className="text-xs font-bold text-white">U</span>
                          ) : (
                            <Sparkles className="w-4 h-4 text-white" />
                          )}
                        </div>
                        <div className="px-4 py-3 rounded-2xl"
                          style={chat.role === 'user'
                            ? { 
                                background: 'linear-gradient(135deg, #a855f7, #9333ea)',
                                color: 'white',
                                borderBottomRightRadius: '0.25rem'
                              }
                            : { 
                                backgroundColor: 'rgba(30, 41, 59, 0.8)',
                                color: '#e2e8f0',
                                border: '1px solid rgba(51, 65, 85, 0.5)',
                                borderBottomLeftRadius: '0.25rem'
                              }
                          }
                        >
                          <p className="text-sm leading-relaxed">{chat.content}</p>
                        </div>
                      </div>
                      {chat.timestamp && (
                        <p className={`text-[10px] text-slate-500 mt-1 ${chat.role === 'user' ? 'text-right pr-10' : 'pl-10'}`}>
                          {formatTime(chat.timestamp)}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
                
                {isLoading && (
                  <div className="flex justify-start animate-slide-up">
                    <div className="max-w-[85%]">
                      <div className="flex items-end gap-2">
                        <div className="w-8 h-8 rounded-lg flex items-center justify-center" style={{ background: 'linear-gradient(135deg, #3b82f6, #2563eb)' }}>
                          <Sparkles className="w-4 h-4 text-white" />
                        </div>
                        <div className="px-4 py-3 rounded-2xl border" style={{ backgroundColor: 'rgba(30, 41, 59, 0.8)', borderColor: 'rgba(51, 65, 85, 0.5)', borderBottomLeftRadius: '0.25rem' }}>
                          <div className="flex items-center gap-2">
                            <Loader2 className="w-4 h-4 animate-spin" style={{ color: '#60a5fa' }} />
                            <span className="text-sm text-slate-400">Processing...</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
                
                {error && (
                  <div className="flex justify-center">
                    <div className="flex items-center gap-2 px-4 py-2 rounded-lg" style={{ backgroundColor: 'rgba(239, 68, 68, 0.1)', border: '1px solid rgba(239, 68, 68, 0.2)' }}>
                      <AlertCircle className="w-4 h-4" style={{ color: '#f87171' }} />
                      <span className="text-sm" style={{ color: '#f87171' }}>{error}</span>
                    </div>
                  </div>
                )}
                
                <div ref={chatEndRef} />
              </div>

              {/* Example Queries */}
              <div className="px-5 py-3 border-t border-slate-700/30">
                <p className="text-[10px] text-slate-500 mb-2 uppercase tracking-wider">Example Queries</p>
                <div className="flex flex-wrap gap-2">
                  {exampleQueries.map((example, index) => (
                    <button
                      key={index}
                      onClick={() => handleSend(example.query)}
                      disabled={isLoading}
                      className="px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-200 flex items-center gap-1.5"
                      style={{
                        backgroundColor: 'rgba(139, 92, 246, 0.1)',
                        border: '1px solid rgba(139, 92, 246, 0.2)',
                        color: '#a78bfa',
                      }}
                      onMouseEnter={(e) => {
                        e.currentTarget.style.backgroundColor = 'rgba(139, 92, 246, 0.2)';
                        e.currentTarget.style.borderColor = 'rgba(139, 92, 246, 0.4)';
                      }}
                      onMouseLeave={(e) => {
                        e.currentTarget.style.backgroundColor = 'rgba(139, 92, 246, 0.1)';
                        e.currentTarget.style.borderColor = 'rgba(139, 92, 246, 0.2)';
                      }}
                    >
                      {example.label}
                      <ChevronRight className="w-3 h-3" />
                    </button>
                  ))}
                </div>
              </div>

              {/* Input Area */}
              <div className="p-5 border-t border-slate-700/50">
                <div className="flex gap-3">
                  <input 
                    className="flex-1 input-field text-sm"
                    placeholder="Ask anything about your data... (e.g., Show all complaints)"
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    onKeyPress={handleKeyPress}
                    disabled={isLoading}
                  />
                  <button 
                    onClick={() => handleSend()}
                    disabled={isLoading || !message.trim()}
                    className="btn-primary flex items-center gap-2"
                  >
                    {isLoading ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Send className="w-4 h-4" />
                    )}
                    <span className="hidden sm:inline">Send</span>
                  </button>
                </div>
                <p className="text-[10px] text-slate-500 mt-2 text-center">
                  Press Enter to send • AI-powered SQL generation
                </p>
              </div>
            </div>
          </div>

          {/* Right Panel - SQL & Data */}
          <div className="col-span-5 flex flex-col">
            <div className="glass-card flex flex-col h-full">
              <div className="p-5 border-b border-slate-700/50">
                <div className="section-header mb-0">
                  <div className="w-8 h-8 rounded-lg flex items-center justify-center" style={{ backgroundColor: 'rgba(16, 185, 129, 0.2)' }}>
                    <Table2 className="w-4 h-4" style={{ color: '#34d399' }} />
                  </div>
                  <span className="text-base font-semibold text-slate-100">SQL & Results</span>
                </div>
              </div>

              <div className="flex flex-col flex-1 overflow-hidden">
                {/* SQL Query Box */}
                <div className="p-5 pb-3">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <Code className="w-4 h-4 text-slate-400" />
                      <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">Generated SQL</span>
                    </div>
                    <button 
                      onClick={() => navigator.clipboard.writeText(sqlQuery)}
                      className="text-xs hover:text-blue-300 transition-colors"
                      style={{ color: '#60a5fa' }}
                    >
                      Copy
                    </button>
                  </div>
                  <div className="rounded-xl p-4 font-mono text-sm overflow-x-auto max-h-32 border" 
                    style={{ 
                      backgroundColor: 'rgba(15, 23, 42, 0.8)',
                      color: '#93c5fd',
                      borderColor: 'rgba(51, 65, 85, 0.5)'
                    }}
                  >
                    <pre className="whitespace-pre-wrap break-words">{sqlQuery}</pre>
                  </div>
                </div>

                {/* Data Table */}
                <div className="flex-1 overflow-hidden flex flex-col px-5 pb-5">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <Table2 className="w-4 h-4 text-slate-400" />
                      <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">
                        Results {tableData.length > 0 && `(${tableData.length} rows)`}
                      </span>
                    </div>
                    {tableData.length > 0 && (
                      <button className="flex items-center gap-1 text-xs hover:text-blue-300 transition-colors" style={{ color: '#60a5fa' }}>
                        <RefreshCw className="w-3 h-3" />
                        Refresh
                      </button>
                    )}
                  </div>
                  
                  <div className="flex-1 overflow-auto rounded-xl border bg-slate-900/50" style={{ borderColor: 'rgba(51, 65, 85, 0.5)' }}>
                    {tableData.length === 0 ? (
                      <div className="flex flex-col items-center justify-center h-full text-slate-500 p-8">
                        <Table2 className="w-12 h-12 mb-3 opacity-20" />
                        <p className="text-sm">No data to display</p>
                        <p className="text-xs mt-1">Send a query to see results</p>
                      </div>
                    ) : (
                      <table className="data-table">
                        <thead>
                          <tr>
                            {Object.keys(tableData[0]).map((key) => (
                              <th key={key} className="first:rounded-tl-lg last:rounded-tr-lg">
                                {key}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {tableData.map((row, rowIndex) => (
                            <tr key={rowIndex}>
                              {Object.values(row).map((val, colIndex) => (
                                <td key={colIndex} title={String(val)}>
                                  {String(val)}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </div>
                </div>
              </div>
            </div>
          </div>

        </div>
      </main>
    </div>
  );
}