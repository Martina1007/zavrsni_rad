// Modul za obradu i automatsko prepoznavanje registarskih oznaka (ANPR - YOLOv5s + fast-plate-ocr)
import { Capacitor } from '@capacitor/core'
import { postavke } from './postavke'

const ENV_ANPR_URL = (import.meta.env.VITE_ANPR_API_URL || '').trim()
const ENV_ANPR_API_KEY = (import.meta.env.VITE_ANPR_API_KEY || '').trim()

let zadnjiUspjesanUrl = null

// Omogućuje upis samo IP adrese (npr. "192.168.43.12") ili pune URL adrese
export function normalizirajAnprUrl(unos) {
  let tekst = String(unos || '').trim()
  if (!tekst) return ''
  if (!/^https?:\/\//i.test(tekst)) {
    tekst = `http://${tekst}`
  }
  tekst = tekst.replace(/\/+$/, '')
  if (!/:\d+(\/|$)/.test(tekst) && !tekst.startsWith('https://')) {
    tekst = `${tekst}:8000`
  }
  if (!/\/api\/prepoznaj$/i.test(tekst)) {
    tekst = `${tekst}/api/prepoznaj`
  }
  return tekst
}

// Zadana adresa ANPR servisa: fizički mobitel preko USB (adb reverse) koristi 127.0.0.1,
// Android emulator koristi 10.0.2.2, a web preglednik localhost
export function zadaniAnprUrl() {
  if (ENV_ANPR_URL) return ENV_ANPR_URL
  if (Capacitor.getPlatform() === 'android') {
    return 'http://127.0.0.1:8000/api/prepoznaj'
  }
  return 'http://localhost:8000/api/prepoznaj'
}

export function aktivnaAnprAdresa() {
  return normalizirajAnprUrl(postavke.anprUrl) || zadaniAnprUrl()
}

export function dohvatiKandidateAnprUrl() {
  const lista = []
  const rucni = normalizirajAnprUrl(postavke.anprUrl)
  if (rucni) lista.push(rucni)
  if (ENV_ANPR_URL && !lista.includes(ENV_ANPR_URL)) lista.push(ENV_ANPR_URL)

  if (Capacitor.getPlatform() === 'android') {
    for (const u of ['http://127.0.0.1:8000/api/prepoznaj', 'http://10.0.2.2:8000/api/prepoznaj']) {
      if (!lista.includes(u)) lista.push(u)
    }
  } else if (!lista.includes('http://localhost:8000/api/prepoznaj')) {
    lista.push('http://localhost:8000/api/prepoznaj')
  }

  // Ako već znamo koji kandidat radi (npr. tijekom Live skeniranja), stavi ga prvog
  if (zadnjiUspjesanUrl && lista.includes(zadnjiUspjesanUrl)) {
    return [zadnjiUspjesanUrl, ...lista.filter((u) => u !== zadnjiUspjesanUrl)]
  }
  return lista
}

export const jeAnprAktivan = true

const DIJAKRITICI = {
  Č: 'C',
  Ć: 'C',
  Š: 'S',
  Ž: 'Z',
  Đ: 'D',
}

// Normalizacija za usporedbu s bazom i OCR-om: "ČK-123 ab" -> "CK123AB"
export function normalizirajRegistraciju(tekst) {
  return String(tekst || '')
    .toUpperCase()
    .replace(/[ČĆŠŽĐ]/g, (z) => DIJAKRITICI[z] || z)
    .replace(/[^A-Z0-9]/g, '')
}

// Lijepi prikaz velikim slovima (zadržava hrvatske dijakritičke znakove ČĆŠŽĐ)
export function urediUnosRegistracije(tekst) {
  return String(tekst || '')
    .toUpperCase()
    .replace(/[^A-Z0-9ČĆŠŽĐ-\s]/g, '')
    .trim()
}

function zaglavljaZahtjeva() {
  return ENV_ANPR_API_KEY ? { 'X-API-Key': ENV_ANPR_API_KEY } : {}
}

async function fetchSTimeoutom(url, opcije, timeoutMs) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    return await fetch(url, { ...opcije, signal: controller.signal })
  } finally {
    clearTimeout(timer)
  }
}

// Provjera je li ANPR poslužitelj dostupan (/health)
export async function testirajAnprVezu() {
  let zadnjaGreska = new Error('ANPR servis nije dostupan')
  for (const url of dohvatiKandidateAnprUrl()) {
    const healthUrl = url.replace(/\/api\/prepoznaj\/?$/, '/health')
    try {
      const odgovor = await fetchSTimeoutom(healthUrl, { headers: zaglavljaZahtjeva() }, 3500)
      if (odgovor.ok) {
        zadnjiUspjesanUrl = url
        return await odgovor.json()
      }
    } catch (err) {
      zadnjaGreska = err
    }
  }
  throw zadnjaGreska
}

// Slanje fotografije (URL/dataURL ili Blob iz Live kamere) na FastAPI ANPR servis (YOLOv5s + OCR)
export async function prepoznajRegistraciju(izvorSlike, { timeoutMs = 20000 } = {}) {
  const kandidati = dohvatiKandidateAnprUrl()
  if (!kandidati.length || !izvorSlike) {
    return { dostupno: false, registracija: null, pouzdanost: null, bbox: null, vrijemeMs: null }
  }

  const blob = izvorSlike instanceof Blob ? izvorSlike : await (await fetch(izvorSlike)).blob()
  let zadnjaGreska = new Error('ANPR servis nije dostupan')

  for (const url of kandidati) {
    const formData = new FormData()
    formData.append('image', blob, 'tablica.jpg')
    try {
      const odgovor = await fetchSTimeoutom(
        url,
        { method: 'POST', body: formData, headers: zaglavljaZahtjeva() },
        timeoutMs,
      )
      if (!odgovor.ok) {
        zadnjaGreska = new Error('ANPR servis nije dostupan')
        continue
      }
      zadnjiUspjesanUrl = url
      const podaci = await odgovor.json()
      return {
        dostupno: true,
        registracija: podaci.registracija || podaci.plate || null,
        pouzdanost: podaci.pouzdanost ?? podaci.confidence ?? null,
        yoloPouzdanost: podaci.yolo_pouzdanost ?? null,
        bbox: Array.isArray(podaci.bbox) && podaci.bbox.length === 4 ? podaci.bbox : null,
        vrijemeMs: podaci.vrijeme_ms ?? null,
        yoloMs: podaci.yolo_ms ?? null,
        ocrMs: podaci.ocr_ms ?? null,
        model: podaci.model || null,
        sveTablice: podaci.sve_tablice || [],
      }
    } catch (err) {
      zadnjaGreska = err
    }
  }

  throw zadnjaGreska
}
