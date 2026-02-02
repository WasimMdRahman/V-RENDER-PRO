import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Upload, Zap, Timer, CheckCircle, Cpu, Layers, Slice, Settings, Monitor, Plus, Trash2 } from 'lucide-react';
import './index.css';

const EFFECTS = [
  { id: 'none', name: 'Original' },
  { id: 'blur', name: 'Gaussian Blur' },
  { id: 'brightness_inc', name: 'Brightness +' },
  { id: 'brightness_dec', name: 'Brightness -' },
  { id: 'contrast_inc', name: 'Contrast +' },
  { id: 'saturation_inc', name: 'Saturation Boost' },
  { id: 'exposure', name: 'Exposure Shift' },
  { id: 'sharpness', name: 'Sharpness' },
  { id: 'gamma', name: 'Gamma Correct' },
  { id: 'opacity', name: '60% Opacity' },
  { id: 'grayscale', name: 'Black & White' },
  { id: 'sepia', name: 'Retro Sepia' }
];

const App = () => {
  const [file, setFile] = useState(null);
  const [duration, setDuration] = useState(0);
  const [mode, setMode] = useState('10s'); // '10s', 'custom', 'whole'
  const [segments, setSegments] = useState([]);
  const [wholeEffect, setWholeEffect] = useState('none');

  const [jobId, setJobId] = useState(null);
  const [jobData, setJobData] = useState(null);
  const [status, setStatus] = useState('idle'); // idle, processing, completed
  const [showResult, setShowResult] = useState(false);

  // Get video duration when file is selected
  useEffect(() => {
    if (file) {
      const video = document.createElement('video');
      video.preload = 'metadata';
      video.onloadedmetadata = () => {
        console.log("VIDEO LOADED: Duration =", video.duration);
        setDuration(video.duration);
        // Initialize segments based on default mode
        initSegments('10s', video.duration);
      };
      video.src = URL.createObjectURL(file);
    }
  }, [file]);

  const initSegments = (newMode, totalDur) => {
    const d = totalDur || duration;
    if (newMode === '10s') {
      const count = Math.ceil(d / 10);
      const s = [];
      for (let i = 0; i < count; i++) {
        s.push({ start: i * 10, duration: Math.min(10, d - (i * 10)), effect: 'none', label: `Segment ${i + 1}` });
      }
      setSegments(s);
    } else if (newMode === 'custom') {
      setSegments([{ start: 0, duration: Math.min(10, d), effect: 'none', label: 'Custom 1' }]);
    } else {
      setSegments([{ start: 0, duration: d, effect: wholeEffect, label: 'Full Video' }]);
    }
  };

  const handleModeChange = (newMode) => {
    setMode(newMode);
    initSegments(newMode);
  };

  const updateSegment = (idx, key, val) => {
    const s = [...segments];
    s[idx][key] = val;
    setSegments(s);
  };

  const addSegment = () => {
    const last = segments[segments.length - 1];
    const nextStart = last ? last.start + last.duration : 0;
    if (nextStart >= duration) return;
    setSegments([...segments, {
      start: nextStart,
      duration: Math.min(10, duration - nextStart),
      effect: 'none',
      label: `Custom ${segments.length + 1}`
    }]);
  };

  const removeSegment = (idx) => {
    setSegments(segments.filter((_, i) => i !== idx));
  };

  useEffect(() => {
    let interval;
    if (jobId && status === 'processing') {
      interval = setInterval(async () => {
        try {
          const res = await fetch(`http://localhost:8000/status/${jobId}`);
          const data = await res.json();
          setJobData(data);
          if (data.status === 'completed') {
            setStatus('completed');
            clearInterval(interval);
          }
        } catch (err) { console.error(err); }
      }, 1000);
    }
    return () => clearInterval(interval);
  }, [jobId, status]);

  const startRendering = async () => {
    setStatus('processing');
    const formData = new FormData();
    formData.append('file', file);

    // Map labels to include the human-readable effect name for the result badges
    const config = (mode === 'whole'
      ? [{ start: 0, duration: duration, effect: wholeEffect }]
      : segments).map((s, idx) => ({
        ...s,
        label: EFFECTS.find(e => e.id === s.effect)?.name || `Segment ${idx + 1}`
      }));

    formData.append('config', JSON.stringify(config));

    const res = await fetch('http://localhost:8000/render', { method: 'POST', body: formData });
    const data = await res.json();
    setJobId(data.job_id);
  };

  return (
    <div className="dashboard">
      <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="glass-card">
        <header style={{ textAlign: 'center', marginBottom: '2rem' }}>
          <Cpu size={32} color="var(--primary)" style={{ marginBottom: '1rem' }} />
          <h1 className="heading-gradient">V-RENDER PRO</h1>
          <p style={{ color: 'var(--text-secondary)' }}>Advanced Parallel Compute Engine</p>
        </header>

        <AnimatePresence mode="wait">
          {status === 'idle' && (
            <motion.div key="setup">
              <div className="upload-zone" onClick={() => document.getElementById('fileInput').click()}>
                <Upload size={40} color="var(--primary)" style={{ marginBottom: '1rem' }} />
                <h3>{file ? file.name : "Select Video Source"}</h3>
                <input type="file" id="fileInput" hidden accept="video/*" onChange={(e) => setFile(e.target.files[0])} />
              </div>

              {file && (
                <>
                  <div className="mode-row">
                    <button className={`mode-btn ${mode === '10s' ? 'active' : ''}`} onClick={() => handleModeChange('10s')}>
                      <Slice size={16} /> 10s SEGMENTS
                    </button>
                    <button className={`mode-btn ${mode === 'custom' ? 'active' : ''}`} onClick={() => handleModeChange('custom')}>
                      <Settings size={16} /> CUSTOM SEGMENTS
                    </button>
                    <button className={`mode-btn ${mode === 'whole' ? 'active' : ''}`} onClick={() => handleModeChange('whole')}>
                      <Monitor size={16} /> WHOLE VIDEO
                    </button>
                  </div>

                  <div className="config-section">
                    {mode === 'whole' ? (
                      <div className="segment-editor">
                        <span>Apply effect to entire video:</span>
                        <select value={wholeEffect} onChange={(e) => setWholeEffect(e.target.value)}>
                          {EFFECTS.map(e => <option key={e.id} value={e.id}>{e.name}</option>)}
                        </select>
                      </div>
                    ) : (
                      <div className="segments-list">
                        {segments.map((s, idx) => (
                          <div key={idx} className="segment-editor">
                            <div className="seg-info">
                              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                <strong>{s.label}</strong>
                                <span className="effect-badge" style={{ fontSize: '0.65rem', padding: '0.1rem 0.6rem' }}>
                                  {EFFECTS.find(e => e.id === s.effect)?.name || 'Original'}
                                </span>
                              </div>
                              <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                                {s.start.toFixed(1)}s - {(s.start + s.duration).toFixed(1)}s
                              </span>
                            </div>
                            <div className="seg-controls">
                              {mode === 'custom' && (
                                <input
                                  type="number"
                                  value={s.duration}
                                  onChange={(e) => updateSegment(idx, 'duration', parseFloat(e.target.value))}
                                  style={{ width: '60px' }}
                                />
                              )}
                              <select value={s.effect} onChange={(e) => updateSegment(idx, 'effect', e.target.value)}>
                                {EFFECTS.map(e => <option key={e.id} value={e.id}>{e.name}</option>)}
                              </select>
                              {mode === 'custom' && (
                                <button onClick={() => removeSegment(idx)} className="icon-btn-danger"><Trash2 size={14} /></button>
                              )}
                            </div>
                          </div>
                        ))}
                        {mode === 'custom' && (
                          <button onClick={addSegment} className="add-btn"><Plus size={14} /> ADD SEGMENT</button>
                        )}
                      </div>
                    )}
                  </div>

                  <div style={{ textAlign: 'center', marginTop: '3rem' }}>
                    <button className="btn-primary" onClick={startRendering}>
                      <Zap size={20} style={{ marginRight: '10px' }} />
                      EXECUTE CLUSTER RENDER
                    </button>
                  </div>
                </>
              )}
            </motion.div>
          )}

          {status === 'processing' && (
            <motion.div key="processing" style={{ textAlign: 'center', padding: '2rem' }}>
              <div className="loading-spinner" />
              <h2 style={{ marginTop: '2rem' }}>Allocating Cores: {jobData?.segments_completed || 0}/{jobData?.segments_total || '?'}</h2>
              <div className="progress-container" style={{ marginTop: '2rem' }}>
                <motion.div className="progress-bar" animate={{ width: `${(jobData?.segments_completed / jobData?.segments_total) * 100}%` }} />
              </div>
              {jobData?.estimated_time && (
                <p style={{ marginTop: '1rem', opacity: 0.7, fontSize: '0.9rem' }}>
                  Estimated Time: ~{Math.ceil(jobData.estimated_time)}s
                </p>
              )}
            </motion.div>
          )}

          {status === 'completed' && (
            <motion.div key="done">
              <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
                <CheckCircle size={48} color="var(--success)" />
                <h2>Rendering Successful!</h2>
                <button className="btn-primary" onClick={() => setShowResult(!showResult)} style={{ marginTop: '1rem' }}>
                  <Layers size={16} /> {showResult ? "HIDE GRID" : "PREVIEW RESULTS"}
                </button>
              </div>

              <div className="stats-grid">
                <div className="stat-card">
                  <div className="stat-label">SEQUENTIAL TIME</div>
                  <div className="stat-value" style={{ color: 'var(--accent)' }}>{jobData?.sequential_time.toFixed(2)}s</div>
                </div>
                <div className="stat-card" style={{ border: '1px solid var(--success)' }}>
                  <div className="stat-label">PARALLEL TIME</div>
                  <div className="stat-value" style={{ color: 'var(--success)' }}>{jobData?.parallel_time.toFixed(2)}s</div>
                </div>
              </div>

              {showResult && (
                <div style={{ marginTop: '3rem' }}>
                  <h3>Parallel Output Segments</h3>
                  <div className="segments-grid">
                    {jobData.segments.map((url, i) => (
                      <div key={i} className="stat-card">
                        <video src={url} controls style={{ width: '100%', borderRadius: '8px' }} />
                        <div className="effect-badge" style={{ marginTop: '8px' }}>{jobData.labels[i]}</div>
                      </div>
                    ))}
                  </div>
                  <div style={{ marginTop: '3rem', textAlign: 'center' }}>
                    <h3>Final Exported Video</h3>
                    {jobData.result_url ? (
                      <div>
                        <video
                          src={jobData.result_url}
                          controls
                          autoPlay
                          loop
                          style={{ width: '100%', maxWidth: '800px', borderRadius: '1rem', border: '2px solid var(--primary)', display: 'block', margin: '0 auto' }}
                          onError={(e) => console.error("Video Error:", e)}
                        />
                        <a href={jobData.result_url} download="final_render.mp4" className="btn-primary" style={{ marginTop: '1rem', display: 'inline-flex', alignItems: 'center', gap: '8px' }}>
                          <Zap size={16} /> DOWNLOAD VIDEO
                        </a>
                      </div>
                    ) : (
                      <div style={{ color: 'red' }}>Error: Video URL not found.</div>
                    )}
                  </div>
                </div>
              )}

              <div style={{ textAlign: 'center', marginTop: '3rem' }}>
                <button onClick={() => setStatus('idle')} className="btn-primary" style={{ background: 'transparent', border: '1px solid gray' }}>NEW TASK</button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>
    </div>
  );
};

export default App;
