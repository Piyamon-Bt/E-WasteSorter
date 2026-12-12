import { describe, expect, it } from 'vitest'
import { mismatchedDeviceType, photosDeviceType } from './identity'

describe('mismatchedDeviceType', () => {
  it('names the other type when the model clearly belongs to it', () => {
    expect(mismatchedDeviceType('laptop', 'Apple iPhone 8')).toBe('mobile')
    expect(mismatchedDeviceType('mobile', 'Apple MacBook Air')).toBe('laptop')
    expect(mismatchedDeviceType('mobile', 'Samsung Galaxy Book 3')).toBe('laptop')
    expect(mismatchedDeviceType('laptop', 'Samsung Galaxy S23')).toBe('mobile')
  })

  it('says nothing when the type matches or the name is not clear', () => {
    expect(mismatchedDeviceType('mobile', 'Apple iPhone 8')).toBeNull()
    expect(mismatchedDeviceType('laptop', 'Lenovo ThinkPad X1')).toBeNull()
    expect(mismatchedDeviceType('laptop', 'Acme Model 5')).toBeNull()
    expect(mismatchedDeviceType(null, 'Apple iPhone 8')).toBeNull()
  })
})

describe('photosDeviceType', () => {
  const suggestion = (...names: [string, string][]) => ({
    evidence_strength: 'weak' as const,
    candidates: names.map(([brand, model]) => ({ brand, model, evidence: '' })),
    visible_specs: [],
    notes: 'The photos show an Apple iPhone, not a laptop.',
  })

  it('names the other type when every clear candidate belongs to it', () => {
    expect(photosDeviceType('laptop', suggestion(['Apple', 'iPhone 8'], ['Apple', 'iPhone 7']))).toBe('mobile')
  })

  it('says nothing when a candidate matches the chosen type, or none is clear', () => {
    expect(photosDeviceType('laptop', suggestion(['Apple', 'iPhone 8'], ['Apple', 'MacBook Air']))).toBeNull()
    expect(photosDeviceType('laptop', suggestion(['Acme', 'Model 5']))).toBeNull()
    expect(photosDeviceType('mobile', suggestion(['Apple', 'iPhone 8']))).toBeNull()
    expect(photosDeviceType('laptop', null)).toBeNull()
  })
})
