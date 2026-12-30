<template>
  <q-page padding>
    <div class="sadrzaj-stranice q-gutter-y-md">
      <!-- Kartica za zonu kontrole, kameru uživo i unos registarske oznake -->
      <q-card class="kartica-mob q-pa-md">
        <div class="text-h6 text-weight-bold q-mb-sm">{{ $t('kontrola.naslov') }}</div>

        <!-- Odabir aktivne zone kontrole (pamti se u postavkama) -->
        <q-select
          v-model="postavke.aktivnaZonaKontroleId"
          :options="opcijeZona"
          option-value="value"
          option-label="label"
          emit-value
          map-options
          outlined
          dense
          :label="$t('kontrola.zonaKontrole')"
          :hint="$t('kontrola.zonaKontroleUputa')"
          class="q-mb-md"
          @update:model-value="rezultat = null"
        >
          <template #prepend><q-icon name="map" color="primary" /></template>
        </q-select>

        <!-- 1. Prikaz kamere uživo (Live Scan) -->
        <div v-if="liveAktivan" class="pregled-kamere-spremnik relative-position q-mb-sm">
          <div class="pregled-kamere-okvir full-width">
            <video ref="videoEl" autoplay playsinline muted class="live-video" />
            <div v-if="liveBboxStil" class="anpr-bbox" :style="liveBboxStil" />
            <div class="live-oznaka-gore">
              <q-spinner-dots color="light-green-4" size="16px" />
              <span>{{ $t('kontrola.liveSkeniranjeAktivno') }}</span>
              <span v-if="liveZadnjeVrijemeMs != null" class="text-light-green-3">
                · {{ $t('kontrola.vrijemeObrade', { ms: Math.round(liveZadnjeVrijemeMs) }) }}
              </span>
            </div>
          </div>
          <q-btn
            round
            dense
            size="sm"
            icon="close"
            color="negative"
            class="absolute-top-right q-ma-xs"
            @click="zaustaviLive"
          />
        </div>

        <!-- 2. Prikaz uslikane / učitane fotografije sa zelenim okvirom detekcije (bbox) -->
        <div v-else-if="foto" class="pregled-kamere-spremnik relative-position q-mb-sm">
          <div class="pregled-kamere-okvir">
            <img :src="foto" class="pregled-kamere" alt="Fotografija vozila" />
            <div v-if="fotoBboxStil" class="anpr-bbox" :style="fotoBboxStil">
              <span v-if="anprOcitano" class="anpr-bbox__oznaka">
                {{ anprOcitano }} · {{ Math.round((anprPouzdanost ?? 0) * 100) }}%
              </span>
            </div>
          </div>
          <q-btn
            round
            dense
            size="sm"
            icon="close"
            color="dark"
            class="absolute-top-right q-ma-xs"
            @click="oslobodiFoto"
          />
        </div>

        <!-- 3. Prazan okvir kamere -->
        <div v-else class="okvir-kamere q-pa-lg text-center rounded-borders q-mb-sm">
          <q-icon name="document_scanner" size="44px" color="grey-5" />
          <div class="text-caption text-grey-7 q-mt-xs">{{ $t('kontrola.uputaKamera') }}</div>
        </div>

        <!-- Glavni gumb: Skeniraj uživo (AI) -->
        <q-btn
          unelevated
          :color="liveAktivan ? 'negative' : 'secondary'"
          :icon="liveAktivan ? 'videocam_off' : 'center_focus_strong'"
          no-caps
          size="md"
          class="full-width q-mb-sm"
          :label="liveAktivan ? $t('kontrola.zaustaviSkeniranje') : $t('kontrola.skenirajUzivo')"
          @click="liveAktivan ? zaustaviLive() : pokreniLive()"
        />

        <!-- Sekundarni gumbi: Uslikaj i Galerija (@capacitor/camera) -->
        <div class="row q-col-gutter-sm q-mb-sm">
          <div class="col-6">
            <q-btn
              outline
              color="primary"
              icon="photo_camera"
              no-caps
              class="full-width"
              :label="$t('kontrola.uslikaj')"
              @click="uslikaj"
            />
          </div>
          <div class="col-6">
            <q-btn
              outline
              color="primary"
              icon="photo_library"
              no-caps
              class="full-width"
              :label="$t('kontrola.galerija')"
              @click="izGalerije"
            />
          </div>
        </div>

        <!-- Brza sklopka za automatsku provjeru naplate nakon očitanja -->
        <q-toggle
          v-model="postavke.autoProvjeraAnpr"
          dense
          color="primary"
          :label="$t('kontrola.autoProvjeraLabel')"
          class="q-mb-md text-caption"
        />

        <!-- Status automatskog AI prepoznavanja tablice -->
        <q-banner v-if="ocitavamTablicu" dense rounded class="bg-blue-1 text-primary q-mb-md">
          <template #avatar>
            <q-spinner color="primary" size="22px" />
          </template>
          <div class="text-caption text-weight-medium">{{ $t('kontrola.anprUcitavanje') }}</div>
        </q-banner>

        <!-- Obavijest o radu bez interneta (lokalna pohrana i retroaktivno slanje) -->
        <q-banner v-if="!online" dense rounded class="bg-amber-1 text-dark q-mb-md">
          <template #avatar>
            <q-icon name="cloud_off" color="warning" />
          </template>
          <div class="text-caption">{{ $t('kontrola.offlineNapomena') }}</div>
        </q-banner>

        <!-- Unos registarske oznake (automatski puni ANPR model ili ručni ispravak) -->
        <q-form @submit="online ? provjeri() : spremiOffline()">
          <q-input
            v-model="registracija"
            :label="$t('kontrola.upisiTablicu')"
            :hint="$t('kontrola.tablicaUputa')"
            outlined
            maxlength="20"
            input-class="text-uppercase text-weight-bold text-h6"
            class="q-mb-sm"
            :loading="ocitavamTablicu"
            :rules="[
              (v) => !!v?.trim() || $t('greske.obavezno'),
              (v) => normalizirajRegistraciju(v).length >= 3 || $t('greske.neispravnaTablica'),
            ]"
            @update:model-value="naRucnuPromjenuTablice"
          >
            <template #prepend><q-icon name="directions_car" color="primary" /></template>
            <template v-if="registracija" #append>
              <q-icon name="close" class="cursor-pointer" @click="ocistiSve" />
            </template>
          </q-input>

          <!-- Prikaz ANPR telemetrije i vremena obrade kad je tablica automatski očitana -->
          <div v-if="anprOcitano" class="row items-center q-gutter-xs q-mb-md">
            <q-chip dense color="blue-1" text-color="primary" icon="smart_toy">
              {{
                $t('kontrola.anprOcitanoTekst', {
                  reg: anprOcitano,
                  postotak: Math.round((anprPouzdanost ?? 0) * 100),
                })
              }}
            </q-chip>
            <q-chip
              v-if="anprVrijemeMs != null"
              dense
              color="green-1"
              text-color="positive"
              icon="speed"
            >
              {{ $t('kontrola.vrijemeObrade', { ms: Math.round(anprVrijemeMs) }) }}
            </q-chip>
            <q-chip v-if="jeRucnoIspravljeno" dense color="amber-2" text-color="dark" icon="edit">
              {{ $t('kontrola.anprIspravljeno') }}
            </q-chip>
          </div>
          <div v-else class="q-mb-sm" />

          <!-- Kad nema interneta: GPS i napomena su dostupni odmah za lokalno spremanje -->
          <div v-if="!online" class="q-gutter-y-sm q-mb-md">
            <q-field :label="$t('kontrola.lokacijaKontrole')" stack-label outlined dense>
              <template #prepend><q-icon name="place" color="primary" /></template>
              <template #control>
                <div v-if="lokacija" class="self-center full-width text-caption">
                  {{ lokacija.lat.toFixed(5) }}, {{ lokacija.lng.toFixed(5) }}
                </div>
                <div v-else class="self-center full-width text-caption text-grey-7">
                  {{ $t('plati.nemaLokacije') }}
                </div>
              </template>
              <template #append>
                <q-btn
                  flat
                  round
                  dense
                  icon="my_location"
                  :loading="trazimLokaciju"
                  @click="dohvatiLokaciju"
                />
              </template>
            </q-field>

            <q-input
              v-model="napomena"
              :label="$t('kontrola.napomena')"
              outlined
              dense
              type="textarea"
              autogrow
            />
          </div>

          <q-btn
            v-if="online"
            type="submit"
            color="primary"
            size="lg"
            unelevated
            no-caps
            icon="search"
            class="full-width"
            :label="$t('kontrola.provjeriGumb')"
            :loading="provjeravam"
          />
          <q-btn
            v-else
            type="submit"
            color="warning"
            text-color="dark"
            size="lg"
            unelevated
            no-caps
            icon="save"
            class="full-width"
            :label="$t('kontrola.spremiLokalnoGumb')"
            :loading="spremam"
          />
        </q-form>
      </q-card>

      <!-- Kontrole spremljene na uređaj koje čekaju povratak interneta -->
      <RedZaSlanje />

      <!-- Rezultat provjere naplate (3 statusa: placeno, kriva_zona, nije_placeno) -->
      <q-card
        v-if="rezultat"
        class="kartica-mob overflow-hidden"
        :style="{ borderTop: '6px solid ' + bojaStatusa }"
      >
        <q-card-section :class="klasaZaglavljaStatusa">
          <div class="row items-center no-wrap">
            <q-icon :name="ikonaStatusa" size="40px" class="q-mr-md" />
            <div>
              <div class="text-h6 text-weight-bold">{{ naslovStatusa }}</div>
              <div class="text-subtitle2">{{ registracija }}</div>
            </div>
          </div>
        </q-card-section>

        <!-- Detalji aktivne karte (za placeno i kriva_zona) -->
        <q-card-section v-if="rezultat.karta_id" class="q-gutter-y-xs">
          <q-banner
            v-if="statusRezultata === 'kriva_zona'"
            dense
            rounded
            class="bg-amber-1 text-dark q-mb-sm"
          >
            <template #avatar><q-icon name="warning" color="warning" /></template>
            <div class="text-caption text-weight-medium">
              {{
                $t('kontrola.krivaZonaOpis', {
                  placenaZona: rezultat.zona_naziv || '',
                  trazenaZona: rezultat.trazena_zona_naziv || '',
                })
              }}
            </div>
          </q-banner>

          <div class="row justify-between">
            <span class="text-grey-7">{{ $t('karte.zona') }}</span>
            <span class="text-weight-bold">{{ rezultat.zona_naziv }}</span>
          </div>
          <div class="row justify-between">
            <span class="text-grey-7">{{ $t('karte.vrijediDo') }}</span>
            <span
              class="text-weight-bold"
              :class="statusRezultata === 'placeno' ? 'text-positive' : 'text-warning'"
            >
              {{ formatDatumVrijeme(rezultat.vrijeme_isteka) }}
            </span>
          </div>
          <div class="row justify-between">
            <span class="text-grey-7">{{ $t('kontrola.preostalo') }}</span>
            <span class="text-weight-bold">
              {{ formatTrajanjeMinuta(rezultat.preostalo_minuta) }}
            </span>
          </div>
          <div v-if="rezultat.vlasnik_ime" class="row justify-between">
            <span class="text-grey-7">{{ $t('kontrola.korisnik') }}</span>
            <span>{{ rezultat.vlasnik_ime }}</span>
          </div>
        </q-card-section>

        <q-card-section v-else>
          <p class="q-mb-none text-negative">{{ $t('kontrola.nemaVazeceKarte') }}</p>
        </q-card-section>

        <!-- Opcija izdavanja Dnevne parkirne karte (DPK) kod prekršaja -->
        <template v-if="statusRezultata !== 'placeno'">
          <q-separator />
          <q-card-section class="q-py-sm">
            <q-item tag="label" dense class="q-px-none">
              <q-item-section>
                <q-item-label class="text-weight-bold text-negative">
                  {{ $t('kontrola.izdajDpk') }}
                </q-item-label>
                <q-item-label caption>
                  {{ $t('kontrola.dpkIznos', { iznos: formatEuro(iznosDpk) }) }}
                </q-item-label>
              </q-item-section>
              <q-item-section side>
                <q-toggle v-model="izdajDpk" color="negative" />
              </q-item-section>
            </q-item>
          </q-card-section>
        </template>

        <q-separator />

        <!-- GPS lokacija i napomena za spremanje zapisnika kontrole -->
        <q-card-section class="q-gutter-y-sm">
          <q-field :label="$t('kontrola.lokacijaKontrole')" stack-label outlined dense>
            <template #prepend><q-icon name="place" color="primary" /></template>
            <template #control>
              <div v-if="lokacija" class="self-center full-width text-caption">
                {{ lokacija.lat.toFixed(5) }}, {{ lokacija.lng.toFixed(5) }}
              </div>
              <div v-else class="self-center full-width text-caption text-grey-7">
                {{ $t('plati.nemaLokacije') }}
              </div>
            </template>
            <template #append>
              <q-btn
                flat
                round
                dense
                icon="my_location"
                :loading="trazimLokaciju"
                @click="dohvatiLokaciju"
              />
            </template>
          </q-field>

          <q-input
            v-model="napomena"
            :label="$t('kontrola.napomena')"
            outlined
            dense
            type="textarea"
            autogrow
          />

          <div class="row q-col-gutter-sm q-pt-xs">
            <div class="col-7">
              <q-btn
                unelevated
                color="primary"
                icon="save"
                no-caps
                class="full-width"
                :label="$t('kontrola.spremiZapisnik')"
                :loading="spremam"
                @click="spremiZapisnik"
              />
            </div>
            <div class="col-5">
              <q-btn
                outline
                color="primary"
                icon="share"
                no-caps
                class="full-width"
                :label="$t('karte.podijeli')"
                @click="podijeliRezultat"
              />
            </div>
          </div>
        </q-card-section>
      </q-card>
    </div>
  </q-page>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { useQuasar } from 'quasar'
import { useI18n } from 'vue-i18n'
import { Capacitor } from '@capacitor/core'
import { Camera } from '@capacitor/camera'
import { Geolocation } from '@capacitor/geolocation'
import { Share } from '@capacitor/share'
import {
  jeAnprAktivan,
  normalizirajRegistraciju,
  urediUnosRegistracije,
  prepoznajRegistraciju,
} from '@/services/anpr'
import { provjeriRegistraciju, spremiFotoKontrole, spremiKontrolu } from '@/services/kontrola'
import { dodajURed } from '@/services/red'
import { dohvatiZone, dohvatiCacheZona, kartaUrl, porukaGreskeBaze } from '@/services/parking'
import { postavke } from '@/services/postavke'
import { online } from '@/services/mreza'
import { formatEuro, formatDatumVrijeme, formatTrajanjeMinuta } from '@/utils/format'
import RedZaSlanje from '@/components/RedZaSlanje.vue'

const $q = useQuasar()
const { t } = useI18n()

const zone = ref([])
const foto = ref(null)
const registracija = ref('')
const rezultat = ref(null)
const napomena = ref('')
const lokacija = ref(null)

// ANPR telemetrija, bbox okvir, latencija i DPK
const anprOcitano = ref(null)
const anprPouzdanost = ref(null)
const anprBbox = ref(null)
const anprVrijemeMs = ref(null)
const izdajDpk = ref(false)

// Live Scan (kamera uživo)
const liveAktivan = ref(false)
const videoEl = ref(null)
const liveBbox = ref(null)
const liveZadnjeVrijemeMs = ref(null)
let liveStream = null
let liveTimer = null
let liveZahtjevUTijeku = false
let liveUzastopneGreske = 0

const trazimLokaciju = ref(false)
const ocitavamTablicu = ref(false)
const provjeravam = ref(false)
const spremam = ref(false)

const OPCIJE_SLIKE = { quality: 70, webUseInput: true }

function bboxUStil(bbox) {
  if (!Array.isArray(bbox) || bbox.length !== 4) return null
  const [x1, y1, x2, y2] = bbox
  return {
    left: `${(x1 * 100).toFixed(2)}%`,
    top: `${(y1 * 100).toFixed(2)}%`,
    width: `${Math.max(2, (x2 - x1) * 100).toFixed(2)}%`,
    height: `${Math.max(2, (y2 - y1) * 100).toFixed(2)}%`,
  }
}

const fotoBboxStil = computed(() => bboxUStil(anprBbox.value))
const liveBboxStil = computed(() => bboxUStil(liveBbox.value))

const opcijeZona = computed(() => [
  { label: t('kontrola.sveZone'), value: null },
  ...zone.value.map((z) => ({
    label: `${z.sifra} – ${z.naziv}`,
    value: z.id,
  })),
])

const aktivnaZona = computed(
  () => zone.value.find((z) => z.id === postavke.aktivnaZonaKontroleId) || null,
)

const jeRucnoIspravljeno = computed(() => {
  if (!anprOcitano.value) return false
  return (
    normalizirajRegistraciju(anprOcitano.value) !== normalizirajRegistraciju(registracija.value)
  )
})

const statusRezultata = computed(() => {
  if (!rezultat.value) return null
  if (rezultat.value.status_naplate) return rezultat.value.status_naplate
  return rezultat.value.placeno ? 'placeno' : 'nije_placeno'
})

const bojaStatusa = computed(() => {
  if (statusRezultata.value === 'placeno') return '#1b873f'
  if (statusRezultata.value === 'kriva_zona') return '#ef6c00'
  return '#c62828'
})

const klasaZaglavljaStatusa = computed(() => {
  if (statusRezultata.value === 'placeno') return 'bg-positive text-white'
  if (statusRezultata.value === 'kriva_zona') return 'bg-warning text-dark'
  return 'bg-negative text-white'
})

const ikonaStatusa = computed(() => {
  if (statusRezultata.value === 'placeno') return 'check_circle'
  if (statusRezultata.value === 'kriva_zona') return 'warning'
  return 'cancel'
})

const naslovStatusa = computed(() => {
  if (statusRezultata.value === 'placeno') return t('kontrola.placeno')
  if (statusRezultata.value === 'kriva_zona') return t('kontrola.krivaZona')
  return t('kontrola.nijePlaceno')
})

const iznosDpk = computed(() => {
  if (rezultat.value?.trazena_zona_dpk != null) return Number(rezultat.value.trazena_zona_dpk)
  if (aktivnaZona.value?.cijena_dpk != null) return Number(aktivnaZona.value.cijena_dpk)
  return 15.0
})

function naRucnuPromjenuTablice(v) {
  registracija.value = urediUnosRegistracije(v)
  // Ako kontrolor ručno izmijeni tablicu, brišemo stari rezultat da ne ostane pogrešan status
  if (rezultat.value) {
    rezultat.value = null
    izdajDpk.value = false
  }
}

async function ucitajZone() {
  try {
    zone.value = online.value ? await dohvatiZone(true) : dohvatiCacheZona()
  } catch {
    zone.value = dohvatiCacheZona()
  }
  if (
    postavke.aktivnaZonaKontroleId != null &&
    !zone.value.some((z) => z.id === postavke.aktivnaZonaKontroleId)
  ) {
    postavke.aktivnaZonaKontroleId = null
  }
}

function oslobodiFoto() {
  if (foto.value?.startsWith('blob:')) {
    URL.revokeObjectURL(foto.value)
  }
  foto.value = null
  anprBbox.value = null
}

function mozePrikazatiSliku(url) {
  return new Promise((resolve) => {
    const img = new Image()
    img.onload = () => resolve(true)
    img.onerror = () => resolve(false)
    img.src = url
  })
}

async function primijeniAnprRezultat(anpr) {
  const procitano = urediUnosRegistracije(anpr.registracija)
  registracija.value = procitano
  anprOcitano.value = procitano
  anprPouzdanost.value = anpr.pouzdanost ?? null
  anprBbox.value = anpr.bbox ?? null
  anprVrijemeMs.value = anpr.vrijemeMs ?? null
  const postotak = Math.round((anpr.pouzdanost ?? 0) * 100)
  $q.notify({
    type: 'positive',
    message: t('kontrola.anprPrepoznato', { reg: procitano, postotak }),
    timeout: 2500,
  })
  // Automatska provjera statusa naplate u bazi ako je uključena (uz mogućnost ručnog ispravka)
  if (
    online.value &&
    postavke.autoProvjeraAnpr &&
    normalizirajRegistraciju(procitano).length >= 3
  ) {
    await provjeri()
  }
}

// ----- Live Scan (skeniranje u stvarnom vremenu putem video streama kamere) -----
function zaustaviLive() {
  if (liveTimer) {
    clearTimeout(liveTimer)
    liveTimer = null
  }
  if (liveStream) {
    for (const track of liveStream.getTracks()) {
      track.stop()
    }
    liveStream = null
  }
  liveAktivan.value = false
  liveBbox.value = null
  liveZadnjeVrijemeMs.value = null
  liveZahtjevUTijeku = false
  liveUzastopneGreske = 0
}

function snimiKadarIzVidea(video) {
  const vw = video.videoWidth
  const vh = video.videoHeight
  if (!vw || !vh) return Promise.resolve(null)

  const maxSirina = 960
  const skala = vw > maxSirina ? maxSirina / vw : 1
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(vw * skala)
  canvas.height = Math.round(vh * skala)
  const ctx = canvas.getContext('2d')
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height)

  return new Promise((resolve) => {
    canvas.toBlob((blob) => resolve(blob), 'image/jpeg', 0.8)
  })
}

async function skenirajJedanKadar() {
  if (!liveAktivan.value || liveZahtjevUTijeku) return
  const video = videoEl.value
  if (!video || video.readyState < 2) {
    liveTimer = setTimeout(skenirajJedanKadar, 400)
    return
  }

  liveZahtjevUTijeku = true
  try {
    const blob = await snimiKadarIzVidea(video)
    if (!blob || !liveAktivan.value) return

    const anpr = await prepoznajRegistraciju(blob, { timeoutMs: 5000 })
    liveUzastopneGreske = 0
    liveZadnjeVrijemeMs.value = anpr.vrijemeMs ?? null
    liveBbox.value = anpr.bbox ?? null

    if (anpr.registracija && (anpr.pouzdanost ?? 0) >= 0.7) {
      // Zamrzni kadar kao dokaznu fotografiju i zaustavi kameru uživo
      zaustaviLive()
      oslobodiFoto()
      foto.value = URL.createObjectURL(blob)
      rezultat.value = null
      izdajDpk.value = false
      await primijeniAnprRezultat(anpr)
      return
    }
  } catch {
    liveUzastopneGreske++
    if (liveUzastopneGreske >= 3) {
      zaustaviLive()
      $q.notify({ type: 'warning', message: t('kontrola.anprGreska') })
      return
    }
  } finally {
    liveZahtjevUTijeku = false
  }

  if (liveAktivan.value) {
    liveTimer = setTimeout(skenirajJedanKadar, 650)
  }
}

async function pokreniLive() {
  if (!navigator.mediaDevices?.getUserMedia) {
    $q.notify({ type: 'warning', message: t('kontrola.liveKameraGreska') })
    return
  }

  if (Capacitor.isNativePlatform()) {
    try {
      await Camera.requestPermissions({ permissions: ['camera'] })
    } catch {
      // nastavi s getUserMedia ako plugin ne vrati dopuštenja
    }
  }

  try {
    liveStream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: { ideal: 'environment' },
        width: { ideal: 1280 },
        height: { ideal: 720 },
      },
      audio: false,
    })
  } catch {
    $q.notify({ type: 'warning', message: t('kontrola.liveKameraGreska') })
    return
  }

  oslobodiFoto()
  rezultat.value = null
  anprOcitano.value = null
  anprPouzdanost.value = null
  anprVrijemeMs.value = null
  izdajDpk.value = false
  liveUzastopneGreske = 0
  liveAktivan.value = true

  await nextTick()
  if (videoEl.value) {
    videoEl.value.srcObject = liveStream
    try {
      await videoEl.value.play()
    } catch {
      // autoplay će pokrenuti stream
    }
  }

  liveTimer = setTimeout(skenirajJedanKadar, 500)
}

async function postaviSliku(slika) {
  zaustaviLive()
  oslobodiFoto()
  anprOcitano.value = null
  anprPouzdanost.value = null
  anprVrijemeMs.value = null
  izdajDpk.value = false

  const izvor = slika.webPath || (slika.uri ? Capacitor.convertFileSrc(slika.uri) : null)
  const jeHeic = /\.heic$|\.heif$/i.test(slika.uri || '')
  const jpegThumbnail = slika.thumbnail ? `data:image/jpeg;base64,${slika.thumbnail}` : null

  if (jeHeic && jpegThumbnail) {
    foto.value = jpegThumbnail
  } else if (izvor) {
    try {
      const res = await fetch(izvor)
      const rawBlob = await res.blob()
      const imgBlob = rawBlob.type?.startsWith('image/')
        ? rawBlob
        : new Blob([rawBlob], { type: 'image/jpeg' })
      const blobUrl = URL.createObjectURL(imgBlob)
      if (await mozePrikazatiSliku(blobUrl)) {
        foto.value = blobUrl
      } else {
        URL.revokeObjectURL(blobUrl)
        foto.value = jpegThumbnail || izvor
      }
    } catch {
      foto.value = jpegThumbnail || izvor
    }
  } else if (jpegThumbnail) {
    foto.value = jpegThumbnail
  }

  if (!foto.value) return
  rezultat.value = null

  // Automatsko prepoznavanje tablice putem YOLOv5s + fast-plate-ocr ANPR servisa
  if (jeAnprAktivan) {
    ocitavamTablicu.value = true
    try {
      const anpr = await prepoznajRegistraciju(foto.value)
      if (anpr.registracija) {
        await primijeniAnprRezultat(anpr)
      } else {
        anprVrijemeMs.value = anpr.vrijemeMs ?? null
        $q.notify({ type: 'info', message: t('kontrola.anprNijePronadena') })
      }
    } catch {
      $q.notify({ type: 'warning', message: t('kontrola.anprGreska') })
    } finally {
      ocitavamTablicu.value = false
    }
  }
}

async function uslikaj() {
  zaustaviLive()
  try {
    const slika = await Camera.takePhoto(OPCIJE_SLIKE)
    await postaviSliku(slika)
  } catch {
    // korisnik je odustao ili kamera nije dostupna
  }
}

async function izGalerije() {
  zaustaviLive()
  try {
    const { results } = await Camera.chooseFromGallery(OPCIJE_SLIKE)
    if (results?.length) await postaviSliku(results[0])
  } catch {
    // korisnik je odustao
  }
}

async function dohvatiLokaciju() {
  trazimLokaciju.value = true
  try {
    const poz = await Geolocation.getCurrentPosition({ enableHighAccuracy: true, timeout: 10000 })
    lokacija.value = { lat: poz.coords.latitude, lng: poz.coords.longitude }
  } catch {
    $q.notify({ type: 'warning', message: t('plati.lokacijaNedostupna') })
  } finally {
    trazimLokaciju.value = false
  }
}

onMounted(() => {
  ucitajZone()
  if (postavke.autoLokacija) dohvatiLokaciju()
})

async function provjeri() {
  provjeravam.value = true
  izdajDpk.value = false
  try {
    rezultat.value = await provjeriRegistraciju(
      registracija.value,
      postavke.aktivnaZonaKontroleId ?? null,
    )
  } catch (err) {
    $q.notify({ type: 'negative', message: porukaGreskeBaze(err, t) })
  } finally {
    provjeravam.value = false
  }
}

async function spremiOffline() {
  spremam.value = true
  try {
    await dodajURed(
      {
        zonaId: postavke.aktivnaZonaKontroleId ?? null,
        registracijaUnos: registracija.value,
        statusNaplate: statusRezultata.value,
        kartaId: rezultat.value?.karta_id ?? null,
        anprOcitano: anprOcitano.value,
        anprPouzdanost: anprPouzdanost.value,
        rucnoIspravljeno: jeRucnoIspravljeno.value,
        dpkIzdana: statusRezultata.value !== 'placeno' && izdajDpk.value,
        dpkIznos: statusRezultata.value !== 'placeno' && izdajDpk.value ? iznosDpk.value : null,
        lat: lokacija.value?.lat ?? null,
        lng: lokacija.value?.lng ?? null,
        napomena: napomena.value,
      },
      foto.value,
    )
    $q.notify({ type: 'warning', message: t('red.spremljenoLokalno'), timeout: 3500 })
    ocistiSve()
  } catch (err) {
    $q.notify({ type: 'negative', message: porukaGreskeBaze(err, t) })
  } finally {
    spremam.value = false
  }
}

async function spremiZapisnik() {
  if (!rezultat.value) return
  if (!online.value) {
    await spremiOffline()
    return
  }

  spremam.value = true
  const status = statusRezultata.value
  const dpk = status !== 'placeno' && izdajDpk.value
  try {
    const putanjaFoto = foto.value ? await spremiFotoKontrole(foto.value) : null
    await spremiKontrolu({
      zonaId: postavke.aktivnaZonaKontroleId ?? null,
      registracijaUnos: registracija.value,
      statusNaplate: status,
      kartaId: rezultat.value.karta_id ?? null,
      anprOcitano: anprOcitano.value,
      anprPouzdanost: anprPouzdanost.value,
      rucnoIspravljeno: jeRucnoIspravljeno.value,
      dpkIzdana: dpk,
      dpkIznos: dpk ? iznosDpk.value : null,
      foto: putanjaFoto,
      lat: lokacija.value?.lat ?? null,
      lng: lokacija.value?.lng ?? null,
      napomena: napomena.value,
    })
    $q.notify({ type: 'positive', message: t('kontrola.zapisnikSpremljen') })
    ocistiSve()
  } catch (err) {
    if (!online.value || err?.message?.includes('fetch')) {
      spremam.value = false
      await spremiOffline()
      return
    }
    $q.notify({ type: 'negative', message: porukaGreskeBaze(err, t) })
  } finally {
    spremam.value = false
  }
}

async function podijeliRezultat() {
  if (!rezultat.value) return
  const tekst = [
    `${t('kontrola.naslov')}: ${registracija.value}`,
    `Status: ${naslovStatusa.value}`,
    aktivnaZona.value ? `${t('kontrola.zonaKontrolePrikaz')}: ${aktivnaZona.value.naziv}` : '',
    rezultat.value.karta_id
      ? `${t('karte.zona')}: ${rezultat.value.zona_naziv} (${t('karte.vrijediDo')}: ${formatDatumVrijeme(rezultat.value.vrijeme_isteka)})`
      : '',
    statusRezultata.value !== 'placeno' && izdajDpk.value
      ? `${t('kontrola.dpkOznaka')}: ${formatEuro(iznosDpk.value)}`
      : '',
    napomena.value ? `${t('kontrola.napomena')}: ${napomena.value}` : '',
    lokacija.value ? kartaUrl(lokacija.value.lat, lokacija.value.lng) : '',
  ]
    .filter(Boolean)
    .join('\n')

  try {
    await Share.share({ title: `${t('kontrola.naslov')} - ${registracija.value}`, text: tekst })
  } catch {
    // korisnik je zatvorio dijalog dijeljenja
  }
}

function ocistiSve() {
  zaustaviLive()
  oslobodiFoto()
  registracija.value = ''
  rezultat.value = null
  napomena.value = ''
  anprOcitano.value = null
  anprPouzdanost.value = null
  anprVrijemeMs.value = null
  izdajDpk.value = false
}

onUnmounted(() => {
  zaustaviLive()
  oslobodiFoto()
})
</script>
