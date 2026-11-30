import { useApi } from '../hooks/useApi'
import { HBars } from '../charts/charts'
import { DataBadge, Label, Notice, PageHead, Panel, humanize } from '../components/ui'
import { fmtTime } from '../utils/format'

const pct = (v: number | null | undefined, d = 1) => (v == null ? '—' : `${(v * 100).toFixed(d)}%`)

export default function ModelInsights() {
  const { data: p, error, loading } = useApi<any>('/analytics/model-performance')
  if (loading) return <p className="text-muted">Loading…</p>
  if (error || !p) return <><PageHead eyebrow="Model insights" title="No model.">Train a model to populate this page.</PageHead><Notice>{error?.message ?? 'Model report unavailable.'} Run <code className="font-mono">python scripts/check_model.py</code> first. Retrain with the original labelled data, or explicitly choose a synthetic demonstration model.</Notice></>
  const m = p.metrics_test, cm = m.confusion_matrix
  const imp = Object.entries(p.permutation_importance_val as Record<string, number>).map(([k, v]) => ({ name: humanize(k), value: +(v as number).toFixed(4) })).sort((a, b) => a.value - b.value).slice(-10)
  return (
    <div className="space-y-6">
      <PageHead eyebrow="Model insights" title={<>Under the <span className="text-accent">hood.</span></>}>Reported metrics come from the recorded validation and held-out test splits of the active model.</PageHead>
      {p.data_kind === "synthetic" && <Notice><b>Synthetic training data.</b> No labelled real flood dataset was available, so rainfall and labels were simulated. These metrics show the pipeline recovers the simulation's rule; they say nothing about real-world forecast skill.</Notice>}
      {p.label_kind === 'heavy_rain_nowcast' && <Notice><b>Heavy-rain nowcast, not a flood model.</b> No flood-event labels were supplied, so the model predicts imminent heavy rain from recent rainfall. Add real flood events to predict flooding itself.</Notice>}
      <Panel title="Model" right={<DataBadge kind={p.experimental ? 'experimental' : 'model'} />}>
        <div className="row"><Label>Name</Label><span>{p.model_name}</span></div><div className="row"><Label>Version</Label><span className="font-mono">{p.version}</span></div>
        <div className="row"><Label>Trained</Label><span>{fmtTime(p.trained_at)}</span></div><div className="row"><Label>Target</Label><span>{p.target}</span></div><div className="row"><Label>Label kind</Label><span className="font-mono text-sm">{p.label_kind ?? 'n/a'}</span></div>{p.label_notes && <div className="row"><Label>Data notes</Label><span className="text-sm text-muted">{p.label_notes}</span></div>}
        <div className="row"><Label>Validation</Label><span>{p.split.method}; train {p.split.train_rows.toLocaleString()} / val {p.split.val_rows.toLocaleString()} / test {p.split.test_rows.toLocaleString()} rows</span></div>
        <div className="row"><Label>Threshold</Label><span>{p.threshold.toFixed(3)} — {p.threshold_rule}</span></div>
        <div className="row"><Label>Calibration</Label><span>{p.calibration}</span></div>
      </Panel>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Test metrics"><div className="grid grid-cols-2 gap-px bg-line sm:grid-cols-3">{[['Precision', pct(m.precision)], ['Recall', pct(m.recall)], ['F1', pct(m.f1)], ['Miss rate (FNR)', pct(m.false_negative_rate)], ['ROC-AUC', m.roc_auc?.toFixed(3)], ['Average precision', (m.average_precision ?? m.pr_auc)?.toFixed(3)], ['Brier', m.brier.toFixed(4)], ['ECE', m.ece.toFixed(4)], ['Prevalence', pct(m.prevalence)]].map(([k, v]) => <div key={k} className="bg-card p-4"><Label>{k}</Label><div className="mt-1 font-display text-2xl">{v}</div></div>)}</div></Panel>
        <Panel title="Confusion matrix (test)"><div className="grid grid-cols-[auto_1fr_1fr] gap-px bg-line text-center">
          <div className="bg-card" /><div className="bg-card p-2"><Label>Pred. no flood</Label></div><div className="bg-card p-2"><Label>Pred. flood</Label></div>
          <div className="bg-card p-3"><Label>Actual no</Label></div><div className="bg-card p-5 font-display text-2xl">{cm.tn.toLocaleString()}<div className="label">true neg</div></div><div className="bg-card p-5 font-display text-2xl text-warn">{cm.fp.toLocaleString()}<div className="label">false alarm</div></div>
          <div className="bg-card p-3"><Label>Actual yes</Label></div><div className="bg-card p-5 font-display text-2xl text-danger">{cm.fn.toLocaleString()}<div className="label">missed positive zone-hour</div></div><div className="bg-card p-5 font-display text-2xl text-accent">{cm.tp.toLocaleString()}<div className="label">true pos</div></div></div>
          <p className="p-4 text-sm text-muted">Counts represent hourly zone predictions, not unique flood incidents. F2 tuning gives recall greater weight.</p></Panel>
      </div>
      <Panel title="Feature importance · permutation (validation)"><div className="p-4"><HBars data={imp} /></div></Panel>
      <Panel title="Model comparison">
        <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="label">{['Model', 'Val AP', 'Test AP', 'Test recall', 'Test precision'].map(h => <th key={h} className="px-5 py-3 font-normal">{h}</th>)}</tr></thead><tbody>
          {p.model_comparison_validation.map((v: any) => { const t = p.model_comparison_test.find((x: any) => x.model === v.model); return <tr key={v.model} className={`border-t border-line ${v.model === p.model_name ? 'text-accent' : ''}`}><td className="px-5 py-2">{v.model}</td><td className="px-5 py-2">{v.val_pr_auc.toFixed(3)}</td><td className="px-5 py-2">{t?.pr_auc.toFixed(3)}</td><td className="px-5 py-2">{pct(t?.recall)}</td><td className="px-5 py-2">{pct(t?.precision)}</td></tr> })}</tbody></table></div>
        <p className="border-t border-line p-4 text-sm text-muted">Selection used validation average precision only; test columns are reported for transparency.</p></Panel>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Class imbalance"><div className="row"><Label>Train</Label><span>{pct(p.class_balance.train_prevalence)} positive</span></div><div className="row"><Label>Validation</Label><span>{pct(p.class_balance.val_prevalence)} positive</span></div><div className="row"><Label>Test</Label><span>{pct(p.class_balance.test_prevalence)} positive</span></div><p className="p-4 text-sm text-muted">Prevalence differs across periods (different rainy seasons), a distribution shift the model must tolerate. Probabilities were calibrated on validation data only.</p></Panel>
        <Panel title="Known limitations"><ul className="list-disc space-y-2 p-5 pl-8 text-sm text-muted"><li>Predicts waterlogging occurrence in the next 3 h, not depth or arrival time.</li><li>Rainfall inputs are model analysis/forecast, not gauge data; real storms are more local.</li><li>The active three-hour model still uses its original illustrative static features. Real GIS layers are available on the Live Map and in the separate Research experiment.</li><li>Calibration holds only for data resembling the training distribution.</li><li>Not validated against real flood observations; not an official warning.</li></ul></Panel>
      </div>
      <Panel title="Per-zone test performance"><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="label">{['Zone id', 'Positives', 'Recall', 'Precision', 'Miss rate'].map(h => <th key={h} className="px-5 py-3 font-normal">{h}</th>)}</tr></thead><tbody>{p.per_zone_test.map((z: any) => <tr key={z.zone_id} className="border-t border-line"><td className="px-5 py-2">{z.zone_id}</td><td className="px-5 py-2">{z.positives}</td><td className="px-5 py-2">{pct(z.recall)}</td><td className="px-5 py-2">{pct(z.precision)}</td><td className="px-5 py-2">{pct(z.false_negative_rate)}</td></tr>)}</tbody></table></div></Panel>
    </div>
  )
}
