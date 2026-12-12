import type { ConfirmedIdentity, DeviceType, IdentitySuggestion } from '../types/api'

export const NONE = 'none'

export interface Fields {
  brand: string
  model: string
  variant: string
  storage: string
  ram: string
}

export const emptyFields: Fields = { brand: '', model: '', variant: '', storage: '', ram: '' }
const clean = (v: string) => v.trim() || null
const same = (a: string | null, b: string) => (a ?? '').trim().toLowerCase() === b.trim().toLowerCase()

/**
 * Evidence-verified only when the photos gave strong evidence and the user kept that candidate's
 * brand and model unchanged. Everything else is user-confirmed, not verified.
 */
export function buildIdentity(suggestion: IdentitySuggestion, picked: string, f: Fields): ConfirmedIdentity {
  const candidate = picked === NONE ? null : suggestion.candidates[Number(picked)]
  const matchesCandidate = !!candidate && same(candidate.brand, f.brand) && same(candidate.model, f.model)
  return {
    status: matchesCandidate ? 'candidate_selected' : 'confirmed',
    brand: clean(f.brand),
    model: clean(f.model),
    variant: clean(f.variant),
    storage: clean(f.storage),
    ram: clean(f.ram),
    evidence_verified: matchesCandidate && suggestion.evidence_strength === 'strong',
  }
}

// Names that say clearly which kind of device a model is. Anything else gives no warning.
const PHONE_WORDS = /\b(iphone|smartphone|galaxy\s?(s|a|m|z|note|fold|flip)\s?\d*|pixel\s?\d|redmi|poco|oneplus|realme|reno|xperia)\b/i
const LAPTOP_WORDS =
  /\b(macbook|laptop|notebook|chromebook|thinkpad|ideapad|zenbook|vivobook|galaxy\s?book|pixelbook|pavilion|inspiron|latitude|surface\s?(laptop|book))\b/i

/**
 * The device type the model name points to, when it is not the type chosen in step 1.
 * The chosen type sets the checks and the pricing rules, so a mismatch gives a wrong result.
 */
export function mismatchedDeviceType(chosen: DeviceType | null, name: string): DeviceType | null {
  const named: DeviceType | null = LAPTOP_WORDS.test(name) ? 'laptop' : PHONE_WORDS.test(name) ? 'mobile' : null
  return chosen && named && named !== chosen ? named : null
}

/**
 * The device type the photos point to, when it is not the type chosen in step 1.
 * Read from the model candidates only: free text such as "an iPhone, not a laptop" names both types.
 */
export function photosDeviceType(chosen: DeviceType | null, suggestion: IdentitySuggestion | null | undefined): DeviceType | null {
  const names = (suggestion?.candidates ?? []).map((c) => `${c.brand ?? ''} ${c.model ?? ''}`)
  const other = names.map((n) => mismatchedDeviceType(chosen, n)).find(Boolean) ?? null
  // A candidate of the chosen type means the photos are not clearly the other type.
  const agrees = names.some((n) => (LAPTOP_WORDS.test(n) ? 'laptop' : PHONE_WORDS.test(n) ? 'mobile' : null) === chosen)
  return agrees ? null : other
}
