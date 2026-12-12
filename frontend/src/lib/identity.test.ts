import { describe, expect, it } from 'vitest'
import { mismatchedDeviceType } from './identity'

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
