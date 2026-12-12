import type L from 'leaflet'
import { maplibreGL } from '@maplibre/maplibre-gl-leaflet'
import 'maplibre-gl/dist/maplibre-gl.css'

const STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty'
const ATTRIBUTION =
  '<a href="https://openfreemap.org" target="_blank">OpenFreeMap</a> &copy; <a href="https://www.openmaptiles.org/" target="_blank">OpenMapTiles</a> Data from <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a>'

/** Kept in its own module so the large WebGL map library loads only when a map is shown. Throws without WebGL. */
export function addVectorBasemap(m: L.Map) {
  const probe = document.createElement('canvas')
  if (!probe.getContext('webgl2') && !probe.getContext('webgl')) throw new Error('WebGL is not available')
  maplibreGL({ style: STYLE_URL, attribution: ATTRIBUTION } as Parameters<typeof maplibreGL>[0]).addTo(m)
}
