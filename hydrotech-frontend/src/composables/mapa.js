/**
 * Remove um mapa Leaflet com segurança.
 * Se a página é trocada no meio de uma animação de zoom, o Leaflet ainda dispara
 * um timer depois do mapa removido e lança "Cannot read properties of undefined
 * (reading '_leaflet_pos')". Paramos a animação e anulamos esse timer antes.
 */
export function destruirMapa(mapa) {
  if (!mapa) return
  try {
    mapa.stop()
    mapa._onZoomTransitionEnd = () => {}
    mapa.off()
    mapa.remove()
  } catch (e) {
    console.warn('Mapa já removido:', e)
  }
}
