// Servis za administratorsku terensku kontrolu (provjera tablice i zone, privatni Storage sa signed URL, povijest)
import { supabase } from '@/boot/supabase'
import { normalizirajRegistraciju } from './anpr'

const SPREMNIK = 'kontrole'
const TRAJANJE_POTPISA_SEK = 3600 // 1 sat
const cachePotpisa = new Map() // putanja -> { url, isticeMs }

// Provjera statusa naplate preko zaštićene SQL RPC funkcije (provjerava je_admin(), zonu i vrijeme)
export async function provjeriRegistraciju(registracija, zonaId = null, vrijeme = null) {
  const { data, error } = await supabase.rpc('provjeri_registraciju', {
    p_registracija: registracija,
    p_zona_id: zonaId ?? null,
    p_vrijeme: vrijeme ?? null,
  })
  if (error) throw error
  return data
}

// Upload fotografije s kamere u privatni Supabase Storage: kontrole/<admin_id>/<timestamp>.jpg
export async function spremiFotoKontrole(adresaSlike) {
  const {
    data: { user },
  } = await supabase.auth.getUser()
  const datoteka = await (await fetch(adresaSlike)).blob()
  const putanja = `${user.id}/${Date.now()}.jpg`

  const { error } = await supabase.storage
    .from(SPREMNIK)
    .upload(putanja, datoteka, { contentType: 'image/jpeg' })
  if (error) throw error
  return putanja
}

// Dohvaća privremeni potpisani URL (signed URL) za jednu fotografiju iz privatnog spremnika (GDPR)
export async function potpisaniUrlFotoKontrole(putanja) {
  if (!putanja) return null
  const sad = Date.now()
  const spremljeno = cachePotpisa.get(putanja)
  if (spremljeno && spremljeno.isticeMs > sad + 5 * 60 * 1000) {
    return spremljeno.url
  }

  const { data, error } = await supabase.storage
    .from(SPREMNIK)
    .createSignedUrl(putanja, TRAJANJE_POTPISA_SEK)
  if (error || !data?.signedUrl) return null

  cachePotpisa.set(putanja, {
    url: data.signedUrl,
    isticeMs: sad + TRAJANJE_POTPISA_SEK * 1000,
  })
  return data.signedUrl
}

// Grupno potpisivanje više fotografija jednim HTTP zahtjevom (za popis Povijest kontrola)
export async function potpisaniUrloviFotoKontrola(putanje) {
  const rezultat = {}
  const sad = Date.now()
  const zaDohvat = []

  for (const p of putanje) {
    if (!p) continue
    const spremljeno = cachePotpisa.get(p)
    if (spremljeno && spremljeno.isticeMs > sad + 5 * 60 * 1000) {
      rezultat[p] = spremljeno.url
    } else if (!zaDohvat.includes(p)) {
      zaDohvat.push(p)
    }
  }

  if (zaDohvat.length) {
    const { data, error } = await supabase.storage
      .from(SPREMNIK)
      .createSignedUrls(zaDohvat, TRAJANJE_POTPISA_SEK)
    if (!error && Array.isArray(data)) {
      for (const stavka of data) {
        if (stavka.path && stavka.signedUrl) {
          cachePotpisa.set(stavka.path, {
            url: stavka.signedUrl,
            isticeMs: sad + TRAJANJE_POTPISA_SEK * 1000,
          })
          rezultat[stavka.path] = stavka.signedUrl
        }
      }
    }
  }

  return rezultat
}

// Spremanje zapisnika terenske kontrole u bazu (uključuje zonu, ANPR telemetriju i DPK)
export async function spremiKontrolu({
  zonaId = null,
  registracijaUnos,
  statusNaplate,
  kartaId = null,
  anprOcitano = null,
  anprPouzdanost = null,
  rucnoIspravljeno = false,
  dpkIzdana = false,
  dpkIznos = null,
  foto = null,
  lat = null,
  lng = null,
  napomena = null,
  vrijemeKontrole = null,
}) {
  const redak = {
    zona_id: zonaId ?? null,
    registracija_unos: registracijaUnos.trim().toUpperCase(),
    registracija_norm: normalizirajRegistraciju(registracijaUnos),
    status_naplate: statusNaplate,
    karta_id: kartaId,
    anpr_ocitano: anprOcitano ? String(anprOcitano).trim().toUpperCase() : null,
    anpr_pouzdanost: anprPouzdanost != null ? Number(anprPouzdanost) : null,
    rucno_ispravljeno: Boolean(rucnoIspravljeno),
    dpk_izdana: Boolean(dpkIzdana),
    dpk_iznos: dpkIzdana && dpkIznos != null ? Number(dpkIznos) : null,
    foto,
    lat,
    lng,
    napomena: napomena?.trim() || null,
  }
  if (vrijemeKontrole) {
    redak.vrijeme_kontrole = vrijemeKontrole
  }

  const { data, error } = await supabase.from('kontrole').insert(redak).select().single()
  if (error) throw error
  return data
}

export async function dohvatiKontrole() {
  const { data, error } = await supabase
    .from('kontrole')
    .select(
      '*, zona:zone_parkinga(id, sifra, naziv, boja), karta:parkirne_karte(drzava, vrijeme_isteka, iznos, zona:zone_parkinga(id, sifra, naziv))',
    )
    .order('vrijeme_kontrole', { ascending: false })
  if (error) throw error
  return data
}

export async function obrisiKontrolu(kontrola) {
  if (kontrola.foto) {
    cachePotpisa.delete(kontrola.foto)
    await supabase.storage.from(SPREMNIK).remove([kontrola.foto])
  }
  const { error } = await supabase.from('kontrole').delete().eq('id', kontrola.id)
  if (error) throw error
}
