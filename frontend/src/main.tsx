import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, ArrowUpRight, BarChart3, Boxes, Check, ChevronRight, CircleHelp, Clock3, Database, Download, FlaskConical, Layers3, LoaderCircle, Package, Play, RefreshCw, Search, ShieldCheck, SlidersHorizontal, TrendingUp, UploadCloud, X } from 'lucide-react';
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import './styles.css';

type Row = Record<string, any>;
type Page = 'overview' | 'forecast' | 'experiments' | 'inventory' | 'data' | 'monitor';
const pages: { id: Page; label: string; english: string; icon: typeof Activity }[] = [
  { id: 'overview', label: 'Overview', english: 'WORKSPACE OVERVIEW', icon: Layers3 },
  { id: 'forecast', label: 'Forecasts', english: 'FORECAST WORKBENCH', icon: TrendingUp },
  { id: 'experiments', label: 'Model Lab', english: 'MODEL EXPERIMENTS', icon: FlaskConical },
  { id: 'inventory', label: 'Inventory', english: 'INVENTORY SIMULATION', icon: Boxes },
  { id: 'data', label: 'Data Center', english: 'DATA COLLECTIONS', icon: Database },
  { id: 'monitor', label: 'Monitoring', english: 'MODEL MONITORING', icon: Activity },
];
const color = { green: '#24715e', amber: '#d09b42', blue: '#6b8fa6', muted: '#9ba7a1' };
const groups: Row = { intermittent: 'Intermittent', fast: 'High volume', steady: 'Steady' };
const modelNames: Row = { seasonal_naive: 'Last-week same day', seasonal_mean: '4-week weekday mean', lightgbm: 'LightGBM · Uncalibrated', calibrated_global: 'LightGBM · Global calibration', calibrated_group: 'LightGBM · Group calibration' };
const policyNames: Row = { seasonal_mean: 'Historical mean', median: 'Cumulative median', raw_p90: 'Cumulative P90', calibrated_p90: 'Calibrated cumulative P90' };
const num = (x: any, digits = 0) => x == null ? '—' : Number(x).toLocaleString('en-GB', { maximumFractionDigits: digits, minimumFractionDigits: digits });
const pct = (x: any) => x == null ? '—' : num(x * 100, 1) + '%';
const date = (s: string) => s?.slice(0, 10) || '—';
const shortDate = (s: string) => s?.slice(5, 10) || '';
const idShort = (s: string) => s?.slice(-8) || '—';

async function api(path: string, options?: RequestInit) {
  const res = await fetch('/api' + path, options);
  const data = await res.json();
  if (!res.ok) {
    const detail = data.detail;
    throw new Error(typeof detail === 'string' ? detail : detail?.errors?.join('; ') || JSON.stringify(detail));
  }
  return data;
}
function useResource(path: string | null, revision = 0) {
  const [value, setValue] = useState<any>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    setValue(null); setError('');
    if (path) api(path).then(data => { if (active) setValue(data); }).catch(err => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [path, revision]);
  return { value, error };
}
function Empty({ text = 'Import a dataset and complete a training run to get started.' }: { text?: string }) {
  return <div className="empty"><Layers3 size={32} /><p>{text}</p></div>;
}
function Loading() { return <div className="empty"><LoaderCircle className="spin" size={28} /><p>Loading experiment data...</p></div>; }
function Kpi({ label, value, detail, icon: Icon = BarChart3 }: { label: string; value: string; detail: string; icon?: typeof Activity }) {
  return <div className="kpi"><div className="kpi-label">{label}<Icon size={18} /></div><div className="kpi-value">{value}</div><div className="kpi-detail">{detail}</div></div>;
}
function Tag({ children, amber = false }: { children: React.ReactNode; amber?: boolean }) {
  return <span className={'tag' + (amber ? ' amber' : '')}>{children}</span>;
}
const axis = { fontSize: 12, fill: '#75817b' };
const tooltipStyle = { border: '1px solid #e2e8e3', borderRadius: 10, boxShadow: '0 8px 28px #173a3510', fontSize: 14 };
function Panel({ title, subtitle, extra, children, className = '' }: { title: string; subtitle?: string; extra?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return <section className={'panel ' + className}><div className="panel-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{extra}</div>{children}</section>;
}

function App() {
  const [page, setPage] = useState<Page>('overview');
  const [boot, setBoot] = useState<Row>({ datasets: [], runs: [] });
  const [datasetId, setDatasetId] = useState('');
  const [runId, setRunId] = useState('');
  const [seriesId, setSeriesId] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [starting, setStarting] = useState(false);
  const [revision, setRevision] = useState(0);
  const refresh = () => api('/bootstrap').then(setBoot).catch(e => setError(e.message));
  useEffect(() => { refresh(); }, []);
  const active = boot.runs.find((r: Row) => ['queued', 'running'].includes(r.status));
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [active?.id]);
  useEffect(() => {
    if (!datasetId && boot.datasets.length) {
      const latest = boot.runs.find((r: Row) => r.status === 'complete');
      setDatasetId(latest?.dataset_id || boot.datasets[0].id);
    }
  }, [boot.datasets, boot.runs, datasetId]);
  const runs = boot.runs.filter((r: Row) => r.dataset_id === datasetId && r.status === 'complete');
  useEffect(() => {
    if (!runs.some((r: Row) => r.id === runId)) setRunId(runs[0]?.id || '');
  }, [datasetId, boot.runs]);
  const run = runs.find((r: Row) => r.id === runId);
  const dataset = boot.datasets.find((d: Row) => d.id === datasetId);
  const { value: overview, error: overviewError } = useResource(datasetId ? '/datasets/' + datasetId + '/overview' : null, revision);
  useEffect(() => { setSeriesId(''); }, [datasetId]);
  useEffect(() => {
    if (overview?.series.length && !overview.series.some((r: Row) => r.series_id === seriesId)) setSeriesId(overview.series[0].series_id);
  }, [overview, seriesId]);
  async function startTraining() {
    setStarting(true); setError('');
    try {
      await api('/runs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dataset_id: datasetId, trees: 90 }) });
      setNotice('Training submitted. Select the new model version when the run is complete.'); refresh();
    } catch (e: any) { setError(e.message); }
    finally { setStarting(false); }
  }
  const current = pages.find(p => p.id === page)!;
  const shared = { run, runId, overview, seriesId, setSeriesId };
  return <div className="app">
    <aside className="sidebar">
      <a className="brand" href="#" onClick={e => { e.preventDefault(); setPage('overview'); }}><span className="brand-mark"><BarChart3 size={26} /></span><div>StockPilot<small>RETAIL INTELLIGENCE</small></div></a>
      <div className="workspace-label">Workspace <span>Portfolio</span></div>
      <nav aria-label="Primary navigation">{pages.map(p => <button key={p.id} className={page === p.id ? 'nav-item active' : 'nav-item'} onClick={() => setPage(p.id)}><p.icon size={20} />{p.label}{page === p.id && <span className="nav-indicator" />}</button>)}</nav>
      <div className="sidebar-note"><ShieldCheck size={22} /><strong>Every forecast, traceable.</strong><p>Real data. Held-out evaluation.<br />Versioned models and experiments.</p></div>
      <div className="sidebar-footer"><span className="avatar">SP</span><div>Research workspace<small>Local workspace · v1.0</small></div></div>
    </aside>
    <main>
      <header className="topbar"><div className="breadcrumb">StockPilot <ChevronRight size={14} /> {current.label}</div><div className="topbar-right"><span className="status-dot" />Local service<code>{run ? idShort(run.id) : 'No model yet'}</code></div></header>
      <div className="content">
        <div className="page-heading"><div><div className="eyebrow">{current.english}</div><h1>{page === 'overview' ? 'Make every stock decision count.' : current.label}</h1><p>{page === 'overview' ? 'Forecast demand, validate models and compare inventory decisions in one workspace.' : { forecast: 'Explore sales trends and the uncertainty around every forecast.', experiments: 'Compare methods using the same data and chronological evaluation windows.', inventory: 'Set operating assumptions and compare four replenishment policies.', data: 'Reliable forecasts start with complete, traceable data.', monitor: 'Track training jobs and evaluate issued forecasts against incoming actuals.' }[page]}</p></div><button className="button primary" onClick={startTraining} disabled={!datasetId || !!active || starting}>{starting || active ? <LoaderCircle className="spin" size={17} /> : <Play size={17} />} {active ? 'Training in progress' : 'Run experiment'}</button></div>
        <div className="context-bar"><div className="context-field"><Database size={16} /><label htmlFor="dataset">Dataset</label><select id="dataset" value={datasetId} onChange={e => setDatasetId(e.target.value)}>{!boot.datasets.length && <option value="">No dataset yet</option>}{boot.datasets.map((d: Row) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></div><div className="context-field"><Layers3 size={16} /><label htmlFor="version">Model version</label><select id="version" value={runId} onChange={e => setRunId(e.target.value)}>{!runs.length && <option value="">Awaiting first run</option>}{runs.map((r: Row) => <option key={r.id} value={r.id}>{idShort(r.id)} · {date(r.created_at)}</option>)}</select></div>{dataset && <span className="context-date">Data through {dataset.quality.end}</span>}</div>
        {(error || overviewError) && <div role="alert" className="alert error">{error || overviewError}{error && <button aria-label="Dismiss error" onClick={() => setError('')}><X size={16} /></button>}</div>}
        {notice && <div role="status" className="alert success">{notice}<button aria-label="Dismiss notice" onClick={() => setNotice('')}><X size={16} /></button></div>}
        {active && <div className="job-banner"><LoaderCircle size={17} className="spin" /><span>{active.message}</span><progress max="100" value={active.progress} /><b>{active.progress}%</b></div>}
        {page === 'overview' && <Overview {...shared} dataset={dataset} onOpen={(id: string) => { setSeriesId(id); setPage('forecast'); }} setPage={setPage} />}
        {page === 'forecast' && <Forecast {...shared} />}
        {page === 'experiments' && <Experiments {...shared} onOpen={(id: string) => { setSeriesId(id); setPage('forecast'); }} />}
        {page === 'inventory' && <Inventory {...shared} />}
        {page === 'data' && <DataCenter dataset={dataset} overview={overview} onImport={(d: Row) => { refresh(); setDatasetId(d.id); setRevision(r => r + 1); setNotice('Dataset validated and saved. You can now start an experiment.'); }} />}
        {page === 'monitor' && <Monitor run={run} runId={runId} runs={boot.runs} />}
        <footer className="page-footer"><span>StockPilot · Reproducible retail forecasting</span><span>Observed sales are not uncensored demand.</span></footer>
      </div>
    </main>
  </div>;
}

function Overview({ dataset, overview, run, runId, onOpen, setPage }: any) {
  if (!dataset) return <Empty text="Welcome to StockPilot. Import a CSV in Data Center to start your first experiment." />;
  if (!overview) return <Loading />;
  const test = run?.summary.evaluations || [];
  const model = test.find((e: Row) => e.model === 'calibrated_group')?.metrics;
  const baseline = test.find((e: Row) => e.model === 'seasonal_mean')?.metrics;
  const improvement = baseline?.mae ? (baseline.mae - model.mae) / baseline.mae : null;
  const recent = overview.daily.slice(-28).reduce((s: number, r: Row) => s + r.sales, 0);
  return <>
    <div className="hero-strip"><div><span className="mini-label">YOUR FORECASTING DESK</span><h2>Demand changes. Stay prepared.</h2><p>Explore uncertainty, check performance and compare replenishment policies.</p><button className="button hero-button" onClick={() => setPage('forecast')}>Explore forecasts <TrendingUp size={17} /></button></div><div className="hero-art" aria-hidden="true"><svg viewBox="0 0 380 130"><defs><linearGradient id="heroFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#bbd7b2" stopOpacity=".45" /><stop offset="1" stopColor="#bbd7b2" stopOpacity="0" /></linearGradient></defs><path d="M0 115L40 100L76 106L112 70L150 80L190 40L224 62L260 24L300 40L340 10L380 22L380 130L0 130Z" fill="url(#heroFill)" /><path d="M0 115L40 100L76 106L112 70L150 80L190 40L224 62L260 24L300 40L340 10L380 22" fill="none" stroke="#c9dfb9" strokeWidth="3" /></svg><span>OBSERVE · FORECAST · VALIDATE</span></div></div>
    <div className="kpi-grid"><Kpi label="Units sold · last 28 days" value={num(recent)} detail="Observed units sold in the final 28 days." icon={Package} /><Kpi label="Item-store series" value={num(dataset.quality.series)} detail={dataset.quality.stores + ' stores · ' + dataset.quality.common_days + ' days of shared history'} icon={Layers3} /><Kpi label="Held-out MAE" value={num(model?.mae, 3)} detail={improvement == null ? 'Awaiting first run' : 'vs. 4-week mean: ' + (improvement >= 0 ? 'lower by ' : 'higher by ') + pct(Math.abs(improvement))} icon={FlaskConical} /><Kpi label="Interval coverage" value={pct(model?.coverage)} detail="Nominal 80% interval · held-out coverage." icon={ShieldCheck} /></div>
    <div className="grid-two overview-charts"><Panel title="Sales over time" subtitle="Last 180 days of observed sales in the selected dataset." extra={<Tag>Observed history</Tag>}><div className="chart"><ResponsiveContainer><AreaChart data={overview.daily}><defs><linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={color.green} stopOpacity={.20} /><stop offset="1" stopColor={color.green} stopOpacity={.01} /></linearGradient></defs><CartesianGrid strokeDasharray="3 5" vertical={false} stroke="#edf0ec" /><XAxis dataKey="date" tickFormatter={shortDate} tick={axis} minTickGap={45} axisLine={false} tickLine={false} /><YAxis tick={axis} axisLine={false} tickLine={false} width={42} /><Tooltip labelFormatter={v => date(String(v))} contentStyle={tooltipStyle} /><Area isAnimationActive={false} type="monotone" dataKey="sales" name="Actual sales" stroke={color.green} fill="url(#salesFill)" strokeWidth={2} /></AreaChart></ResponsiveContainer></div></Panel><Panel title="The weekly rhythm" subtitle="Mean daily sales per series, grouped by weekday."><div className="chart"><ResponsiveContainer><BarChart data={overview.weekly.map((r: Row) => ({ ...r, label: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][r.weekday] }))}><CartesianGrid vertical={false} stroke="#edf0ec" /><XAxis dataKey="label" tick={axis} axisLine={false} tickLine={false} /><YAxis tick={axis} width={30} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Bar isAnimationActive={false} dataKey="sales" name="Mean sales" fill={color.green} radius={[5, 5, 0, 0]} maxBarSize={34} /></BarChart></ResponsiveContainer></div></Panel></div>
    <Panel title="Items to explore" subtitle="Ranked by sales over the last 28 days. Select an item to explore its forecast." extra={<button className="text-button" onClick={() => setPage('forecast')}>Browse all items</button>}><div className="table-wrap"><table><thead><tr><th>Item</th><th>Store</th><th>Category</th><th>Last 28 days</th><th>Daily mean</th><th>Zero-sales share</th><th /></tr></thead><tbody>{overview.series.slice(0, 6).map((s: Row) => <tr key={s.series_id}><td><button className="item-link" onClick={() => onOpen(s.series_id)}><span className="product-icon"><Package size={17} /></span>{s.item_id}</button></td><td>{s.store_id}</td><td><Tag>{s.category}</Tag></td><td className="numeric">{num(s.recent_units)}</td><td>{num(s.mean_daily, 2)}</td><td>{pct(s.zero_share)}</td><td><button className="icon-button" aria-label={'View ' + s.item_id} onClick={() => onOpen(s.series_id)}><ChevronRight size={18} /></button></td></tr>)}</tbody></table></div></Panel>
    {run && <div className="note"><CircleHelp size={17} /><span>Evaluation window: {run.summary.test_origin} to {run.summary.test_end}. Intervals express uncertainty. 80% is a target coverage level, not a guarantee for each forecast.<a href={'/api/runs/' + runId + '/download/report'}>Download report</a></span></div>}
  </>;
}

function SeriesPicker({ overview, seriesId, setSeriesId }: any) {
  const [search, setSearch] = useState('');
  const choices = (overview?.series || []).filter((s: Row) => s.series_id.toLowerCase().includes(search.toLowerCase()));
  return <div className="series-picker"><div className="search"><Search size={16} /><input aria-label="Search item or store" placeholder="Search item or store..." value={search} onChange={e => setSearch(e.target.value)} /></div><select aria-label="Select item-store series" value={seriesId} onChange={e => setSeriesId(e.target.value)}>{!choices.some((s: Row) => s.series_id === seriesId) && seriesId && <option value={seriesId}>{seriesId}</option>}{choices.map((s: Row) => <option key={s.series_id} value={s.series_id}>{s.item_id + ' · ' + s.store_id}</option>)}</select></div>;
}
function Forecast({ run, runId, overview, seriesId, setSeriesId }: any) {
  const [horizon, setHorizon] = useState(28);
  const [mode, setMode] = useState('future');
  const { value, error } = useResource(runId && seriesId ? '/runs/' + runId + '/forecast?series_id=' + encodeURIComponent(seriesId) + '&horizon=' + horizon : null);
  if (!run) return <Empty />;
  const chart = value ? mode === 'future'
    ? [...value.history.slice(-56).map((r: Row) => ({ date: r.date, actual: r.sales })), ...value.forecast.map((r: Row) => ({ ...r, band: [r.lower, r.upper] }))]
    : value.test.map((r: Row) => ({ ...r, band: [r.lower, r.upper] })) : [];
  const total = value?.forecast.at(-1);
  return <>
    <div className="toolbar"><SeriesPicker overview={overview} seriesId={seriesId} setSeriesId={setSeriesId} /><div className="segmented">{[7, 14, 28].map(h => <button key={h} className={horizon === h ? 'selected' : ''} onClick={() => setHorizon(h)}>{h} days</button>)}</div></div>
    {error && <div className="alert error">{error}</div>}
    {!value ? <Loading /> : <>
      <div className="kpi-grid three"><Kpi label={'Next ' + horizon + ' days · cumulative median'} value={num(total.cumulative_point, 1)} detail="Direct cumulative model, not a sum of daily medians." /><Kpi label="Cumulative prediction interval" value={num(total.cumulative_lower, 1) + ' – ' + num(total.cumulative_upper, 1)} detail="P10-P90 · empirically calibrated" icon={ShieldCheck} /><Kpi label="Sales pattern" value={groups[total.group]} detail={'Data through ' + value.data_cutoff} icon={Package} /></div>
      <Panel title={value.series.item_id + ' · ' + value.series.store_id} subtitle={mode === 'future' ? 'Observed history and issued forecasts · units.' : 'Held-out test window · model frozen before the window.'} extra={<div className="segmented"><button className={mode === 'future' ? 'selected' : ''} onClick={() => setMode('future')}>Future forecast</button><button className={mode === 'test' ? 'selected' : ''} onClick={() => setMode('test')}>Held-out test</button></div>}>
        <div className="chart tall"><ResponsiveContainer><ComposedChart data={chart}><CartesianGrid stroke="#edf0ec" vertical={false} strokeDasharray="3 5" /><XAxis dataKey="date" tickFormatter={shortDate} tick={axis} minTickGap={32} axisLine={false} tickLine={false} /><YAxis tick={axis} width={40} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} labelFormatter={v => date(String(v))} /><Legend /><Area isAnimationActive={false} type="monotone" dataKey="band" name="80% prediction interval" stroke="none" fill={color.green} fillOpacity={.15} connectNulls={false} /><Line isAnimationActive={false} dataKey="actual" name="Actual sales" dot={false} stroke={color.blue} strokeWidth={2} /><Line isAnimationActive={false} dataKey="point" name="Forecast median" dot={false} stroke={color.green} strokeWidth={2.5} strokeDasharray={mode === 'future' ? '5 3' : undefined} />{mode === 'future' && <ReferenceLine x={value.forecast[0]?.date} stroke="#a5afa9" strokeDasharray="4 4" />}</ComposedChart></ResponsiveContainer></div>
      </Panel>
      <div className="note"><CircleHelp size={17} /><span>Shading shows daily prediction intervals. The cumulative interval above comes from a separate model trained on total sales over the horizon. Daily quantiles cannot simply be added.</span></div>
      <Panel title="Daily forecast details" subtitle={'Model ' + idShort(runId) + ' · ' + horizon + ' days'} extra={<a className="button secondary" href={'/api/runs/' + runId + '/download/csv'}><Download size={16} />Export all forecasts</a>}><div className="table-wrap compact"><table><thead><tr><th>Date</th><th>Forecast median</th><th>Lower bound</th><th>Upper bound</th><th>Horizon</th></tr></thead><tbody>{value.forecast.map((r: Row) => <tr key={r.date}><td>{date(r.date)}</td><td className="numeric">{num(r.point, 2)}</td><td>{num(r.lower, 2)}</td><td>{num(r.upper, 2)}</td><td>Day {r.horizon}</td></tr>)}</tbody></table></div></Panel>
    </>}
  </>;
}

function Experiments({ run, runId, onOpen }: any) {
  const { value, error } = useResource(runId ? '/runs/' + runId + '/experiments' : null);
  const { value: failures } = useResource(runId ? '/runs/' + runId + '/failures' : null);
  const [fold, setFold] = useState(4);
  if (!run) return <Empty />;
  if (error) return <div className="alert error">{error}</div>;
  if (!value) return <Loading />;
  const rows = value.evaluations.filter((e: Row) => e.fold === fold);
  const selected = rows.find((e: Row) => e.model === 'calibrated_group');
  const importance = value.importance.slice(0, 8);
  return <>
    <div className="method-strip"><ShieldCheck size={22} /><div><strong>Time moves forward. Information stays in the past.</strong><p>One warmup, three validation windows and one held-out test. Each forecast uses only information available before its origin.</p></div><a className="button secondary" href={'/api/runs/' + runId + '/download/report'}><Download size={16} />Experiment report</a></div>
    <Panel title="Model comparison" subtitle="MAE / RMSSE lower is better. Read coverage together with interval width." extra={<select aria-label="Evaluation window" value={fold} onChange={e => setFold(Number(e.target.value))}>{[4, 3, 2, 1].map(f => <option key={f} value={f}>{f === 4 ? 'Held-out test' : 'Validation window ' + f} · {value.evaluations.find((e: Row) => e.fold === f)?.origin}</option>)}</select>}><div className="table-wrap"><table><thead><tr><th>Model / method</th><th>MAE</th><th>RMSSE</th><th>Coverage</th><th>Width</th><th>Pinball loss</th></tr></thead><tbody>{rows.map((e: Row) => <tr key={e.model} className={e.model === 'calibrated_group' ? 'highlight-row' : ''}><td>{modelNames[e.model] || e.label}</td><td className="numeric">{num(e.metrics.mae, 3)}</td><td>{num(e.metrics.rmsse, 3)}</td><td>{pct(e.metrics.coverage)}</td><td>{num(e.metrics.width, 3)}</td><td>{num(e.metrics.pinball, 3)}</td></tr>)}</tbody></table></div></Panel>
    <div className="grid-two"><Panel title="Performance by sales pattern" subtitle="Group-calibrated model. Groups use past sales only."><div className="table-wrap"><table><thead><tr><th>Sales pattern</th><th>MAE</th><th>Coverage</th><th>Observations</th></tr></thead><tbody>{Object.entries(selected.groups).map(([g, m]: any) => <tr key={g}><td>{groups[g]}</td><td>{num(m.mae, 3)}</td><td>{pct(m.coverage)}</td><td>{num(m.n)}</td></tr>)}</tbody></table></div><p className="panel-footnote">Groups with fewer than five series use global calibration. Overall coverage can hide weaker performance within a group.</p></Panel><Panel title="What drives the model?" subtitle="Split gain in the production median model. Predictive association, not causality."><div className="importance">{importance.map((r: Row) => <div key={r.feature}><span>{r.feature}</span><div><i style={{ width: (r.gain / (importance[0].gain || 1) * 100) + '%' }} /></div><b>{num(r.gain)}</b></div>)}</div></Panel></div>
    <Panel title="Inspect the difficult cases" subtitle="Largest absolute errors in the final test. Select a series to investigate."><div className="table-wrap"><table><thead><tr><th>Item-store</th><th>Pattern</th><th>MAE</th><th>Coverage</th><th>Actual sales</th></tr></thead><tbody>{failures?.slice(0, 6).map((r: Row) => <tr key={r.series_id}><td><button className="text-button" onClick={() => onOpen(r.series_id)}>{r.series_id}</button></td><td>{groups[r.group]}</td><td>{num(r.mae, 3)}</td><td>{pct(r.coverage)}</td><td>{num(r.actual_units)}</td></tr>)}</tbody></table></div></Panel>
    <div className="note"><CircleHelp size={17} /><span>RMSSE is averaged across item-store series, not the official hierarchical M5 WRMSSE. All LightGBM variants share the same median forecast. Calibration changes intervals only and does not guarantee improvement.</span></div>
  </>;
}

function Inventory({ run, runId, overview, seriesId, setSeriesId }: any) {
  const [params, setParams] = useState<Row>({ initial_stock: 30, lead_time: 7, review_period: 7, holding_cost: 0.05, shortage_cost: 2, order_cost: 0 });
  const [result, setResult] = useState<Row | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const requestId = useRef(0);
  // Invalidate before the new context is painted, including on unmount.
  useLayoutEffect(() => {
    requestId.current += 1;
    setResult(null); setError(''); setBusy(false);
    return () => { requestId.current += 1; };
  }, [runId, seriesId, params]);
  if (!run) return <Empty />;
  async function simulate() {
    const request = ++requestId.current;
    setBusy(true); setError(''); setResult(null);
    try {
      const response = await api('/runs/' + runId + '/inventory', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ series_id: seriesId, ...params }) });
      if (request === requestId.current) setResult(response);
    } catch (e: any) {
      if (request === requestId.current) setError(e.message);
    } finally {
      if (request === requestId.current) setBusy(false);
    }
  }
  const fields: [string, string, number, number, number][] = [['initial_stock', 'Initial stock / units', 0, 1000000, 1], ['lead_time', 'Lead time / days', 0, 21, 1], ['review_period', 'Review period / days', 1, 14, 1], ['holding_cost', 'Holding cost / unit / day', 0, 10000, .01], ['shortage_cost', 'Shortage cost / unit', 0, 10000, .1], ['order_cost', 'Cost per order', 0, 10000, .1]];
  const chart = result ? result.policies[0].records.map((r: Row, i: number) => {
    const row: Row = { date: r.date, demand: r.demand };
    result.policies.forEach((p: Row) => { row[p.policy] = p.records[i].inventory; });
    return row;
  }) : [];
  return <>
    <div className="toolbar"><SeriesPicker overview={overview} seriesId={seriesId} setSeriesId={setSeriesId} /><Tag amber>Historical simulation</Tag></div>
    <Panel title="Operating assumptions" subtitle={'Replay of held-out window ' + run.summary.test_origin + ' to ' + run.summary.test_end} extra={<SlidersHorizontal size={20} />}><div className="form-grid">{fields.map(([key, label, min, max, step]) => <label key={key}>{label}<input type="number" min={min} max={max} step={step} value={params[key]} onChange={e => setParams({ ...params, [key]: e.target.value === '' ? '' : Number(e.target.value) })} /></label>)}</div><div className="form-footer"><span>Lead time + review period must be at most 28 days. Use one consistent currency unit for all costs.</span><button className="button primary" disabled={busy || Object.values(params).some(v => v === '')} onClick={simulate}>{busy ? <LoaderCircle className="spin" size={17} /> : <Play size={17} />}Compare policies</button></div></Panel>
    {error && <div className="alert error">{error}</div>}
    {!result ? <Empty text="Set inventory and cost assumptions, then run a traceable simulation." /> : <>
      <Panel title="Four policies. Identical assumptions." subtitle={'Saved simulation ' + idShort(result.id)}><div className="table-wrap"><table><thead><tr><th>Policy</th><th>Total cost</th><th>Fill rate</th><th>Lost units</th><th>Mean stock</th><th>Ending in transit</th></tr></thead><tbody>{result.policies.map((p: Row) => <tr key={p.policy} className={p.policy === 'calibrated_p90' ? 'highlight-row' : ''}><td>{policyNames[p.policy]}</td><td className="numeric">{num(p.summary.total_cost, 2)}</td><td>{pct(p.summary.fill_rate)}</td><td>{num(p.summary.lost_units, 1)}</td><td>{num(p.summary.average_inventory, 1)}</td><td>{num(p.summary.ending_in_transit)}</td></tr>)}</tbody></table></div></Panel>
      <Panel title="Daily inventory trajectories" subtitle="Daily arrivals and ordering precede demand. Unfilled demand is treated as lost sales."><div className="chart tall"><ResponsiveContainer><ComposedChart data={chart}><CartesianGrid stroke="#edf0ec" vertical={false} /><XAxis dataKey="date" tickFormatter={shortDate} tick={axis} /><YAxis tick={axis} /><Tooltip contentStyle={tooltipStyle} labelFormatter={v => date(String(v))} /><Legend />{Object.entries(policyNames).map(([key, name], i) => <Line isAnimationActive={false} key={key} type="stepAfter" dataKey={key} name={String(name)} stroke={[color.muted, color.blue, color.amber, color.green][i]} dot={false} strokeWidth={2} />)}</ComposedChart></ResponsiveContainer></div></Panel>
    </>}
    <div className="note"><CircleHelp size={17} /><span>Sales are a demand proxy; costs and lead times are assumptions. Cumulative P90 is predicted directly and calibrated using pre-test residuals. Ending stock and goods in transit have no terminal valuation. Results are not realized business savings.</span></div>
  </>;
}

function DataCenter({ dataset, overview, onImport }: any) {
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  async function upload(file?: File) {
    if (!file) return;
    setBusy(true); setError('');
    const form = new FormData(); form.append('file', file);
    try { onImport(await api('/datasets/import', { method: 'POST', body: form })); }
    catch (e: any) { setError(e.message); } finally { setBusy(false); }
  }
  return <>
    <Panel title="Import your sales data" subtitle="UTF-8 CSV · up to 30 MB · one row per item, store and day."><div className="upload-zone" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (!busy) upload(e.dataTransfer.files[0]); }}><UploadCloud size={35} /><strong>{busy ? 'Validating and saving...' : 'Drop a CSV here, or choose a file'}</strong><p>Required: date, store_id, item_id, sales<br />Optional: price, category</p><label className="button secondary file-button">{busy ? <LoaderCircle className="spin" size={16} /> : <UploadCloud size={16} />}Choose CSV<input type="file" accept=".csv,text/csv" disabled={busy} onChange={e => { upload(e.target.files?.[0]); e.target.value = ''; }} /></label><a href="/api/template" className="text-button">Download schema example (synthetic, not experiment data)</a></div></Panel>
    {error && <div role="alert" className="alert error">{error}</div>}
    {dataset && <>
      <div className="kpi-grid"><Kpi label="Rows" value={num(dataset.quality.rows)} detail="Unique item-store-date records." icon={Database} /><Kpi label="Shared history" value={num(dataset.quality.common_days) + ' days'} detail={dataset.quality.start + ' to ' + dataset.quality.end} icon={Clock3} /><Kpi label="Zero-sales share" value={pct(dataset.quality.zero_share)} detail="Observed zeros, distinct from missing records." /><Kpi label="Internal missing dates" value={num(dataset.quality.missing_dates)} detail="Internal gaps prevent import." icon={ShieldCheck} /></div>
      <div className="grid-two"><Panel title="Data quality checks" subtitle="Validation performed before import."><div className="check-list">{['Required fields and valid dates', 'Finite, nonnegative sales', 'Unique item-store-date keys', 'Continuous dates and a shared end date'].map(s => <div key={s}><Check size={18} />{s}<Tag>Passed</Tag></div>)}</div>{dataset.quality.warnings.map((s: string) => <div key={s} className="inline-warning">{s}</div>)}</Panel><Panel title="Source and version" subtitle="Trace every experiment to the same dataset."><dl className="metadata"><dt>Dataset</dt><dd>{dataset.name}</dd><dt>Source</dt><dd>{dataset.source.name} <Tag>{dataset.source.type === 'real' ? 'Public observed data' : 'User supplied'}</Tag></dd><dt>Record ID</dt><dd><code>{dataset.id}</code></dd><dt>SHA-256</dt><dd className="hash">{dataset.sha256}</dd></dl>{dataset.source.original && <a className="text-button" href={dataset.source.original} target="_blank" rel="noreferrer">Original data and usage terms <ArrowUpRight size={14} /></a>}</Panel></div>
      {overview && <Panel title="Category mix · last 28 days" subtitle="Observed units in the selected dataset."><div className="category-grid">{overview.categories.map((c: Row) => <div key={c.category}><Package size={22} /><span>{c.category}</span><strong>{num(c.sales)}<small> units</small></strong></div>)}</div></Panel>}
    </>}
  </>;
}

function Monitor({ run, runId, runs }: any) {
  const [revision, setRevision] = useState(0), [busy, setBusy] = useState(false), [message, setMessage] = useState(''), [error, setError] = useState('');
  const { value, error: loadError } = useResource(runId ? '/runs/' + runId + '/monitor' : null, revision);
  const requestId = useRef(0);
  useLayoutEffect(() => {
    requestId.current += 1;
    setMessage(''); setError(''); setBusy(false);
    return () => { requestId.current += 1; };
  }, [runId]);
  async function upload(file?: File) {
    if (!file || !runId) return;
    const request = ++requestId.current;
    setBusy(true); setError(''); setMessage('');
    const form = new FormData(); form.append('file', file);
    try {
      const response = await api('/runs/' + runId + '/observations', { method: 'POST', body: form });
      if (request === requestId.current) {
        setMessage('Matched ' + response.matched_input_rows + ' rows from this upload (' + response.new_matched_rows + ' new, ' + response.updated_rows + ' updated). Total matched: ' + response.matched_rows + '.' + (response.ignored_rows ? ' Ignored ' + response.ignored_rows + ' unmatched rows.' : ''));
        setRevision(r => r + 1);
      }
    } catch (e: any) {
      if (request === requestId.current) setError(e.message);
    } finally {
      if (request === requestId.current) setBusy(false);
    }
  }
  return <>
    <Panel title="Training and version history" subtitle="Run states are saved persistently, including failure messages."><div className="table-wrap"><table><thead><tr><th>Run ID</th><th>Status</th><th>Started</th><th>Duration</th><th>Progress and details</th></tr></thead><tbody>{runs.map((r: Row) => <tr key={r.id}><td><code>{idShort(r.id)}</code></td><td><Tag amber={r.status !== 'complete'}>{{ complete: 'Complete', running: 'Running', queued: 'Queued', failed: 'Failed' }[r.status as string]}</Tag></td><td>{r.created_at.slice(0, 16).replace('T', ' ')} UTC</td><td>{r.summary ? num(r.summary.duration_seconds, 1) + 's' : '—'}</td><td>{r.message}</td></tr>)}</tbody></table></div>{!runs.length && <Empty text="No experiment runs yet." />}</Panel>
    {run && <Panel title="Evaluate issued forecasts with actual sales" subtitle={'Forecasts issued from: ' + run.summary.production_origin + ' for 28 days'} extra={<label className="button secondary file-button">{busy ? <LoaderCircle className="spin" size={16} /> : <UploadCloud size={16} />}Import actuals<input type="file" accept=".csv" disabled={busy} onChange={e => { upload(e.target.files?.[0]); e.target.value = ''; }} /></label>}>
      {(error || loadError) && <div className="alert error">{error || loadError}</div>}{message && <div className="alert success">{message}</div>}
      {value?.provenance && <p className="panel-footnote">Actuals source: {value.provenance.source}. Historical replay is not a live sales connection.</p>}
      {value?.status === 'observed' ? <><div className="kpi-grid three inset"><Kpi label="Matched actuals" value={num(value.matched_rows)} detail="Matched by item, store and date." /><Kpi label="Observed MAE" value={num(value.mae, 3)} detail="Only observed actuals are included." /><Kpi label="Observed coverage" value={pct(value.coverage)} detail="Pending actuals are excluded." /></div><div className="chart"><ResponsiveContainer><ComposedChart data={value.daily}><CartesianGrid stroke="#edf0ec" /><XAxis dataKey="date" tickFormatter={shortDate} tick={axis} /><YAxis yAxisId="error" tick={axis} /><YAxis yAxisId="count" orientation="right" tick={axis} /><Tooltip contentStyle={tooltipStyle} /><Legend /><Line isAnimationActive={false} yAxisId="error" dataKey="mae" name="MAE (left axis)" stroke={color.green} dot={false} /><Bar isAnimationActive={false} yAxisId="count" dataKey="observations" name="Matched rows (right axis)" fill={color.blue} opacity={.25} /></ComposedChart></ResponsiveContainer></div></> : <Empty text="Awaiting subsequent actual sales. No monitoring results yet; historical evaluation is available in Model Lab." />}
    </Panel>}
    {run && <div className="artifact-grid">{[['report', 'Experiment report', 'Protocol and empirical metrics'], ['manifest', 'Reproduction manifest', 'Data hashes, configuration and versions'], ['evaluations', 'Evaluation results', 'Metrics by window and group'], ['backtest', 'Backtest rows', 'Parquet predictions and actuals']].map(([key, title, description]) => <a key={key} href={'/api/runs/' + runId + '/download/' + key}><Download size={22} /><strong>{title}</strong><span>{description}</span></a>)}</div>}
  </>;
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App /></React.StrictMode>);
