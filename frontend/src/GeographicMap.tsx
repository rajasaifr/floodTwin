import { useEffect, useRef, useState } from 'react'
import { Map, NavigationControl, AttributionControl, Popup, setWorkerUrl } from 'maplibre-gl'
import mapWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import 'maplibre-gl/dist/maplibre-gl.css'
import { API, getJson } from './api'

setWorkerUrl(mapWorkerUrl)

type Layer = { id: string; label: string; color: string; kind: 'line' | 'fill' | 'circle'; visible: boolean }
const definitions: Layer[] = [
  { id: 'study_area', label: 'Study boundary', color: '#f5b85d', kind: 'line', visible: true },
  { id: 'river', label: 'Kabul River', color: '#66c8ee', kind: 'line', visible: true },
  { id: 'roads', label: 'Mapped roads', color: '#768da7', kind: 'line', visible: false },
  { id: 'buildings', label: 'Mapped buildings', color: '#8496a7', kind: 'fill', visible: false },
  { id: 'facilities', label: 'Mapped facilities', color: '#f7bf69', kind: 'circle', visible: false },
  { id: 'satellite_water', label: 'AI-detected water', color: '#159de6', kind: 'fill', visible: true },
  { id: 'unosat_20', label: 'UNOSAT 20 Aug', color: '#aa82fa', kind: 'fill', visible: false },
  { id: 'exposed_roads', label: 'Potentially exposed roads', color: '#ff785f', kind: 'line', visible: false },
  { id: 'exposed_buildings', label: 'Exposed buildings', color: '#fa957c', kind: 'fill', visible: false },
  { id: 'rescue_locations', label: 'Scenario locations', color: '#edcc6d', kind: 'circle', visible: false },
]

export function GeographicMap({ section, route, assignments }: { section: string; route?: any; assignments?: any[] }) {
  const container = useRef<HTMLDivElement>(null)
  const mapRef = useRef<Map | null>(null)
  const [layers, setLayers] = useState(definitions)
  const [ready, setReady] = useState(false)
  const [loadedLayers, setLoadedLayers] = useState(0)
  const [renderedFeatures, setRenderedFeatures] = useState(0)
  const [error, setError] = useState('')
  const [rasterMode, setRasterMode] = useState<'satellite_mask' | 'satellite_probability' | 'satellite_vv'>('satellite_mask')
  const [opacity, setOpacity] = useState(65)
  const [showLayers, setShowLayers] = useState(() => window.innerWidth > 600)
  const [basemapUnavailable, setBasemapUnavailable] = useState(false)

  useEffect(() => {
    if (!container.current) return
    const map = new Map({ container: container.current,
      style: { version: 8, sources: { osm: { type: 'raster', tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], tileSize: 256, attribution: '© OpenStreetMap contributors' } },
        layers: [{ id: 'basemap', type: 'raster', source: 'osm', paint: { 'raster-opacity': 0.44 } }],
        glyphs: 'https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf' },
      center: [71.982, 34.012], zoom: 12.3, attributionControl: false })
    map.addControl(new NavigationControl(), 'top-right')
    map.addControl(new AttributionControl({ compact: true }), 'bottom-left')
    map.on('style.load', () => setReady(true))
    map.on('idle', () => setRenderedFeatures(map.queryRenderedFeatures().length))
    map.on('error', event => { if ((event as any).sourceId === 'osm') setBasemapUnavailable(true) })
    mapRef.current = map
    return () => { map.remove(); mapRef.current = null }
  }, [])

  useEffect(() => {
    if (!ready || !mapRef.current) return
    const map = mapRef.current
    let cancelled = false
    layers.filter(item => item.visible).forEach(async item => {
      if (map.getSource(item.id)) return
      try {
        const geo = await getJson(`/dashboard/layers/${item.id}`)
        if (cancelled || !map.getStyle()) return
        map.addSource(item.id, { type: 'geojson', data: geo })
        if (item.kind === 'line') map.addLayer({ id: item.id, type: 'line', source: item.id, paint: { 'line-color': item.color, 'line-width': item.id === 'exposed_roads' ? 4 : 2.2, 'line-opacity': 0.94 } })
        else if (item.kind === 'fill') map.addLayer({ id: item.id, type: 'fill', source: item.id, paint: { 'fill-color': item.color, 'fill-opacity': item.id === 'study_area' ? 0.05 : 0.48, 'fill-outline-color': item.color } })
        else map.addLayer({ id: item.id, type: 'circle', source: item.id, paint: { 'circle-radius': 6, 'circle-color': item.color, 'circle-stroke-color': '#071c30', 'circle-stroke-width': 2 } })
        setLoadedLayers(count => count + 1)
        map.on('click', item.id, event => {
          const properties = event.features?.[0]?.properties || {}
          const entries = Object.entries(properties).filter(([key]) => ['name', 'amenity', 'osm_id', 'exposure_class', 'highway'].includes(key))
          new Popup().setLngLat(event.lngLat).setText(`${item.label}\n${entries.map(([key, value]) => `${key}: ${String(value)}`).join('\n')}`).addTo(map)
        })
      } catch (cause) { setError(String(cause)) }
    })
    layers.forEach(item => { if (map.getLayer(item.id)) map.setLayoutProperty(item.id, 'visibility', item.visible ? 'visible' : 'none') })
    return () => { cancelled = true }
  }, [ready, layers])

  useEffect(() => {
    if (!ready || !mapRef.current || section !== 'Satellite Intelligence') return
    const map = mapRef.current
    const id = 'satellite-raster'
    const name = rasterMode
    let cancelled = false
    getJson(`/dashboard/rasters/${name}/metadata`).then(meta => {
      if (cancelled || !mapRef.current || map.getSource(id)) return
      const [west, south, east, north] = meta.bounds
      map.addSource(id, { type: 'image', url: `${API}/dashboard/rasters/${name}.png`, coordinates: [[west, north], [east, north], [east, south], [west, south]] })
      map.addLayer({ id, type: 'raster', source: id, paint: { 'raster-opacity': opacity / 100 } })
    }).catch(cause => setError(String(cause)))
    return () => { cancelled = true; if (map.getLayer(id)) map.removeLayer(id); if (map.getSource(id)) map.removeSource(id) }
  }, [ready, rasterMode, section])
  useEffect(() => { if (mapRef.current?.getLayer('satellite-raster')) mapRef.current.setPaintProperty('satellite-raster', 'raster-opacity', opacity / 100) }, [opacity])

  useEffect(() => {
    if (!ready || !mapRef.current) return
    const map = mapRef.current
    const data = route?.route_geojson || route?.geometry || route
    if (map.getLayer('active-route')) map.removeLayer('active-route')
    if (map.getSource('active-route')) map.removeSource('active-route')
    if (data?.type) {
      map.addSource('active-route', { type: 'geojson', data })
      map.addLayer({ id: 'active-route', type: 'line', source: 'active-route', paint: { 'line-color': '#fbbf57', 'line-width': 5, 'line-opacity': 0.95 } })
    }
  }, [route, ready])

  useEffect(() => {
    if (!ready || !mapRef.current) return
    const map = mapRef.current
    if (map.getLayer('assignments')) map.removeLayer('assignments')
    if (map.getSource('assignments')) map.removeSource('assignments')
    const features = (assignments || []).map(item => item.route_geojson).filter(Boolean).map(item => item.type === 'Feature' ? item : { type: 'Feature', geometry: item.geometry || item, properties: {} })
    if (features.length) {
      map.addSource('assignments', { type: 'geojson', data: { type: 'FeatureCollection', features } })
      map.addLayer({ id: 'assignments', type: 'line', source: 'assignments', paint: { 'line-color': '#86efac', 'line-width': 3 } })
    }
  }, [assignments, ready])

  useEffect(() => {
    const visible = section === 'Satellite Intelligence' ? ['study_area', 'river', 'roads', 'satellite_water', 'unosat_20'] :
      section === 'Infrastructure Impact' ? ['study_area', 'river', 'exposed_roads', 'exposed_buildings', 'facilities'] :
      section === 'Emergency Routing' ? ['study_area', 'river', 'roads', 'exposed_roads'] :
      section === 'Rescue Optimization' ? ['study_area', 'river', 'rescue_locations'] : ['study_area', 'river', 'roads', 'facilities', 'satellite_water']
    setLayers(current => current.map(item => ({ ...item, visible: visible.includes(item.id) })))
  }, [section])

  return <div className="map-shell" data-map-ready={ready} data-loaded-layers={loadedLayers} data-rendered-features={renderedFeatures}><div className="map" ref={container} /><div className="map-title"><span className="live-dot" /> NOWSHERA · KABUL RIVER <small>34.012° N · 71.982° E</small></div>
    <div className="layer-card"><button className="card-heading layer-heading" aria-expanded={showLayers} onClick={() => setShowLayers(value => !value)}>MAP LAYERS <span>{layers.filter(layer => layer.visible).length} ACTIVE · {showLayers ? 'HIDE' : 'SHOW'}</span></button>{showLayers && <><div className="layer-list">{layers.map(item => <label key={item.id} className="layer-toggle"><input type="checkbox" checked={item.visible} onChange={() => setLayers(current => current.map(layer => layer.id === item.id ? { ...layer, visible: !layer.visible } : layer))} /><i style={{ background: item.color }} />{item.label}</label>)}</div>{section === 'Satellite Intelligence' && <><label className="field">Raster image<select aria-label="Satellite raster" value={rasterMode} onChange={event => setRasterMode(event.target.value as typeof rasterMode)}><option value="satellite_mask">Detected-water mask</option><option value="satellite_probability">Model score</option><option value="satellite_vv">Sentinel-1 VV radar</option></select></label><div className="opacity"><span>Raster opacity {opacity}%</span><input aria-label="Radar overlay opacity" type="range" min="0" max="100" value={opacity} onChange={e => setOpacity(+e.target.value)} /></div></>}</>}</div>
    <div className="map-legend"><span><i className="legend-swatch detected"/>AI-detected water</span><span><i className="legend-swatch reference"/>UNOSAT reference</span><span><i className="legend-swatch exposed"/>Potential road exposure</span></div>
    {basemapUnavailable && <div className="basemap-warning">Online basemap unavailable; cached local overlays remain usable.</div>}
    {error && <div className="map-error">Map layer error: {error}</div>}
    <div className="map-scale">EXPLORE · SCROLL TO ZOOM · CLICK FEATURES</div>
  </div>
}
