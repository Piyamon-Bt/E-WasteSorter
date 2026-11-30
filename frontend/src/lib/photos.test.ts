import { describe, expect, it } from 'vitest'
import { ACCEPT_ATTR, photoKind, preparePhoto, type PhotoDeps } from './photos'

describe('photo formats', () => {
  it('accepts HEIC by MIME type or extension', () => {
    expect(photoKind({ name: 'IMG_0001.HEIC', type: 'image/heic' })).toBe('heic')
    expect(photoKind({ name: 'IMG_0002.heif', type: '' })).toBe('heic')
    expect(photoKind({ name: 'IMG_0003.HEIC', type: 'application/octet-stream' })).toBe('heic')
    expect(ACCEPT_ATTR).toContain('.heic')
  })

  it('keeps standard formats and rejects others', () => {
    expect(photoKind({ name: 'a.jpg', type: 'image/jpeg' })).toBe('standard')
    expect(photoKind({ name: 'a.webp', type: '' })).toBe('standard')
    expect(photoKind({ name: 'a.gif', type: 'image/gif' })).toBe('unsupported')
    expect(photoKind({ name: 'a.pdf', type: 'application/pdf' })).toBe('unsupported')
  })
})

const heic = () => new File([new Uint8Array([0, 0, 0, 24])], 'IMG_0001.HEIC', { type: 'image/heic' })

/** Browser that cannot decode HEIC but can decode the server's JPEG preview. */
function deps(preview: PhotoDeps['preview']): PhotoDeps {
  let calls = 0
  return {
    decode: () => (++calls === 1 ? Promise.reject(new Error('cannot decode')) : Promise.resolve({ width: 800, height: 600 })),
    preview,
  }
}

describe('HEIC previews', () => {
  it('shows a server-made JPEG preview when the browser cannot decode HEIC', async () => {
    const { photo, error } = await preparePhoto(heic(), 'front', deps(() => Promise.resolve(new Blob(['jpeg'], { type: 'image/jpeg' }))))
    expect(error).toBeUndefined()
    expect(photo).toMatchObject({ preview: true, width: 800, height: 600, slot: 'front' })
    expect(photo?.file.name).toBe('IMG_0001.HEIC') // the original file is still what gets analyzed
  })

  it('keeps the HEIC without a preview when the preview service fails', async () => {
    const { photo, error } = await preparePhoto(heic(), 'front', deps(() => Promise.reject(new Error('offline'))))
    expect(error).toBeUndefined()
    expect(photo).toMatchObject({ preview: false })
  })

  it('still rejects undecodable standard images', async () => {
    const jpg = new File([new Uint8Array([1, 2, 3])], 'broken.jpg', { type: 'image/jpeg' })
    const { photo, error } = await preparePhoto(jpg, 'front', deps(() => Promise.reject(new Error('unused'))))
    expect(photo).toBeUndefined()
    expect(error).toContain('could not be read')
  })
})

describe('format variants', () => {
  it.each([
    ['IMG_0001.JPG', 'image/jpeg'],
    ['IMG_0001.JPG', ''],
    ['IMG_0001.JPG', 'application/octet-stream'],
    ['a.jpg', 'image/jpg'],
    ['a.jpg', 'image/pjpeg'],
    ['a.jfif', ''],
    ['A.PNG', 'image/png'],
    ['A.PNG', 'image/x-png'],
    ['b.WEBP', ''],
    ['b.webp', 'application/octet-stream'],
  ])('accepts %s (%s) as a standard image', (name, type) => {
    expect(photoKind({ name, type })).toBe('standard')
  })

  it('accepts HEIC in upper or lower case', () => {
    expect(photoKind({ name: 'IMG_0001.heic', type: 'IMAGE/HEIC' })).toBe('heic')
  })
})
