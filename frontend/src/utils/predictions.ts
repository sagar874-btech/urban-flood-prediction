import type { Prediction } from '../types'
/** Latest prediction per location_id (list endpoint is newest-first). */
export function latestByLocation(items: Prediction[]): Record<number, Prediction> {
  const out: Record<number, Prediction> = {}
  for (const p of items) {
    const age = Date.now() - Date.parse(p.weather_as_of)
    if (Number.isFinite(age) && age >= 0 && age <= 3 * 3600000 && p.location_id != null && !(p.location_id in out)) out[p.location_id] = p
  }
  return out
}
export const GUIDANCE: Record<string, string> = {
  Low: 'Low estimated risk is not an all-clear. Follow official guidance and check conditions again if heavy rain develops.',
  Moderate: 'Stay informed; avoid known low-lying underpasses if rain intensifies.',
  High: 'Avoid low-lying roads and underpasses; move vehicles to higher ground; keep emergency contacts ready.',
  Severe: 'Do not enter flooded roads; move to higher ground if water rises; follow instructions from local authorities.',
}
