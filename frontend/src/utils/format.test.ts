import { fmtMm, riskColor } from './format'
describe('format helpers', () => {
  it('formats missing rainfall as an em dash, never 0', () => { expect(fmtMm(null)).toBe('—'); expect(fmtMm(2.345)).toBe('2.3 mm') })
  it('falls back to neutral colour for unknown categories', () => { expect(riskColor('Severe')).toBe('#FF2D78'); expect(riskColor('???')).toBe('#A6C5C0') })
})
