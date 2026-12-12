import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef, useState } from 'react'

export type Coords = { latitude: number; longitude: number }

// Shown when no pin is set yet: central Bangkok, zoomed out to the city.
const DEFAULT_CENTER: L.LatLngTuple = [13.7563, 100.5018]
const DEFAULT_ZOOM = 11
const PIN_ZOOM = 15

// A CSS pin, so no marker image files need bundling.
const PIN_ICON = L.divIcon({
  className: '',
  html: '<div style="width:22px;height:22px;border-radius:50% 50% 50% 0;background:#e4572e;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4);transform:rotate(-45deg)"></div>',
  iconSize: [22, 22],
  iconAnchor: [11, 22],
})

function addRasterBasemap(m: L.Map) {
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(m)
}

const round = (n: number) => Math.round(n * 1e6) / 1e6

/**
 * Map (OpenFreeMap on OpenStreetMap data; free, no API key) where the user taps or drags a pin to set their location.
 * The exact latitude and longitude are shown under the map and can also be typed in.
 * Only map data is fetched from OpenFreeMap; the pin itself never leaves the browser here.
 */
export function MapPinPicker({ value, onChange }: { value: Coords | null; onChange: (c: Coords) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const marker = useRef<L.Marker | null>(null)
  const onChangeRef = useRef(onChange)
  useEffect(() => {
    onChangeRef.current = onChange
  }, [onChange])

  useEffect(() => {
    if (!box.current) return
    const m = L.map(box.current, { scrollWheelZoom: false }).setView(DEFAULT_CENTER, DEFAULT_ZOOM)
    // OpenFreeMap "Liberty": free vector map (no key, no limits) on OpenStreetMap data, styled closer
    // to Google Maps. The WebGL renderer is loaded only when the map is shown; without WebGL the plain
    // OpenStreetMap tiles are used instead.
    let cancelled = false
    import('./mapStyle')
      .then(({ addVectorBasemap }) => {
        if (!cancelled) addVectorBasemap(m)
      })
      .catch(() => {
        if (!cancelled) addRasterBasemap(m)
      })
    m.on('click', (e: L.LeafletMouseEvent) => onChangeRef.current({ latitude: round(e.latlng.lat), longitude: round(e.latlng.lng) }))
    map.current = m
    return () => {
      cancelled = true
      m.remove()
      map.current = null
      marker.current = null
    }
  }, [])

  // Keep the pin in step with the value, whether it came from a tap, a drag, typing or "Use current location".
  useEffect(() => {
    const m = map.current
    if (!m) return
    if (!value) {
      marker.current?.remove()
      marker.current = null
      return
    }
    const at: L.LatLngTuple = [value.latitude, value.longitude]
    if (!marker.current) {
      marker.current = L.marker(at, { icon: PIN_ICON, draggable: true, keyboard: true, title: 'Your location' }).addTo(m)
      marker.current.on('dragend', () => {
        const p = marker.current!.getLatLng()
        onChangeRef.current({ latitude: round(p.lat), longitude: round(p.lng) })
      })
      m.setView(at, Math.max(m.getZoom(), PIN_ZOOM))
    } else {
      marker.current.setLatLng(at)
      if (!m.getBounds().contains(at)) m.panTo(at)
    }
  }, [value])

  return (
    <div className="space-y-2">
      <div
        ref={box}
        role="application"
        aria-label="Map: tap to place a pin at your location"
        className="z-0 h-72 w-full overflow-hidden rounded-md border border-line"
      />
      <p className="text-[14px] text-muted">Tap the map to place a pin, then drag it to adjust.</p>
      {/* Keyed on the pin, so the fields reset whenever the pin moves. */}
      <CoordFields key={value ? `${value.latitude},${value.longitude}` : 'none'} value={value} onChange={onChange} />
    </div>
  )
}

/** Latitude and longitude as text fields: shows the pin exactly and accepts typed coordinates. */
function CoordFields({ value, onChange }: { value: Coords | null; onChange: (c: Coords) => void }) {
  const [lat, setLat] = useState(value ? String(value.latitude) : '')
  const [lng, setLng] = useState(value ? String(value.longitude) : '')

  const la = Number(lat)
  const lo = Number(lng)
  const valid = lat.trim() !== '' && lng.trim() !== '' && Math.abs(la) <= 90 && Math.abs(lo) <= 180 && !isNaN(la) && !isNaN(lo)

  function commit() {
    if (valid && (la !== value?.latitude || lo !== value?.longitude)) onChange({ latitude: round(la), longitude: round(lo) })
  }

  const field = 'mt-1 min-h-11 w-full rounded-md border border-line px-3 text-[15px] text-ink tabular-nums'
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="block text-[14px] text-muted">
        Latitude
        <input inputMode="decimal" value={lat} placeholder="e.g. 13.7563" onChange={(e) => setLat(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === 'Enter' && commit()} className={field} />
      </label>
      <label className="block text-[14px] text-muted">
        Longitude
        <input inputMode="decimal" value={lng} placeholder="e.g. 100.5018" onChange={(e) => setLng(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === 'Enter' && commit()} className={field} />
      </label>
      {(lat || lng) && !valid && (
        <p role="alert" className="text-[14px] text-danger sm:col-span-2">
          Latitude must be between -90 and 90, longitude between -180 and 180.
        </p>
      )}
    </div>
  )
}
