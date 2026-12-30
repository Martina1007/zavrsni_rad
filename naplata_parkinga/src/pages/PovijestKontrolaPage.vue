<template>
  <q-page padding>
    <div class="sadrzaj-stranice q-gutter-y-md">
      <div class="row items-center">
        <div class="text-h6 text-weight-bold col">{{ $t('izbornik.povijestKontrola') }}</div>
        <q-btn flat round icon="refresh" :disable="!online" :loading="ucitavanje" @click="ucitaj" />
      </div>

      <!-- Kratka statistika terenskih kontrola -->
      <div v-if="kontrole.length" class="row q-col-gutter-sm">
        <div class="col-3">
          <q-card class="kartica-mob q-pa-sm text-center">
            <div class="text-h6 text-weight-bold text-primary">{{ statistika.danas }}</div>
            <div class="text-caption text-grey-7">{{ $t('kontrola.statDanas') }}</div>
          </q-card>
        </div>
        <div class="col-3">
          <q-card class="kartica-mob q-pa-sm text-center">
            <div class="text-h6 text-weight-bold">{{ statistika.ukupno }}</div>
            <div class="text-caption text-grey-7">{{ $t('kontrola.statUkupno') }}</div>
          </q-card>
        </div>
        <div class="col-3">
          <q-card class="kartica-mob q-pa-sm text-center">
            <div class="text-h6 text-weight-bold text-negative">{{ statistika.prekrsaji }}</div>
            <div class="text-caption text-grey-7">{{ $t('kontrola.statNeplaceno') }}</div>
          </q-card>
        </div>
        <div class="col-3">
          <q-card class="kartica-mob q-pa-sm text-center">
            <div class="text-h6 text-weight-bold text-warning">{{ statistika.dpk }}</div>
            <div class="text-caption text-grey-7">{{ $t('kontrola.statDpk') }}</div>
          </q-card>
        </div>
      </div>

      <!-- Pretraga i filtar po statusu -->
      <q-card v-if="kontrole.length" class="kartica-mob q-pa-sm q-gutter-y-sm">
        <q-input
          v-model="pretraga"
          dense
          outlined
          clearable
          :placeholder="$t('kontrola.pretraziTablicu')"
        >
          <template #prepend><q-icon name="search" color="primary" /></template>
        </q-input>
        <div class="row q-gutter-xs">
          <q-chip
            v-for="f in filterOpcije"
            :key="f.value"
            clickable
            dense
            :outline="odabraniStatus !== f.value"
            :color="f.color"
            :text-color="odabraniStatus === f.value ? f.textColor || 'white' : f.color"
            @click="odabraniStatus = f.value"
          >
            {{ f.label }}
          </q-chip>
        </div>
      </q-card>

      <!-- Kontrole spremljene na uređaj bez interneta -->
      <RedZaSlanje />

      <q-list v-if="filtriraneKontrole.length" bordered separator class="kartica-mob">
        <q-item v-for="k in filtriraneKontrole" :key="k.id" clickable @click="otvori(k)">
          <q-item-section avatar>
            <q-avatar rounded size="52px" color="grey-3">
              <q-img v-if="k.foto && fotoUrlovi[k.foto]" :src="fotoUrlovi[k.foto]" ratio="1" />
              <q-icon v-else name="directions_car" color="grey-7" />
            </q-avatar>
          </q-item-section>

          <q-item-section>
            <q-item-label class="text-weight-bold">
              {{ k.registracija_unos }}
              <q-badge
                v-if="k.zona"
                :style="{ backgroundColor: k.zona.boja || '#1565c0' }"
                text-color="white"
                :label="k.zona.sifra"
                class="q-ml-xs"
              />
            </q-item-label>
            <q-item-label caption>{{ formatDatumVrijeme(k.vrijeme_kontrole) }}</q-item-label>
            <q-item-label v-if="k.napomena" caption lines="1">{{ k.napomena }}</q-item-label>
          </q-item-section>

          <q-item-section side>
            <q-badge
              :color="bojaStatusa(k.status_naplate)"
              :text-color="k.status_naplate === 'kriva_zona' ? 'dark' : 'white'"
              :label="tekstStatusa(k.status_naplate)"
            />
            <q-badge
              v-if="k.dpk_izdana"
              color="deep-orange"
              :label="$t('kontrola.dpkOznaka')"
              class="q-mt-xs"
            />
            <q-icon v-if="k.lat" name="place" color="primary" size="18px" class="q-mt-xs" />
          </q-item-section>
        </q-item>
      </q-list>

      <p v-else-if="kontrole.length && !filtriraneKontrole.length" class="text-grey-7">
        {{ $t('kontrola.nemaRezultata') }}
      </p>
      <p v-else-if="!online" class="text-grey-7">{{ $t('kontrola.popisNedostupanOffline') }}</p>
      <p v-else-if="!ucitavanje" class="text-grey-7">{{ $t('kontrola.nemaKontrola') }}</p>

      <q-page-sticky position="bottom-right" :offset="[18, 18]">
        <q-btn fab icon="photo_camera" color="primary" to="/kontrola" />
      </q-page-sticky>
    </div>

    <KontrolaDetailDialog
      v-model="prikaziDetalje"
      :kontrola="odabranaKontrola"
      @obrisano="ucitaj"
    />
  </q-page>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useQuasar } from 'quasar'
import { useI18n } from 'vue-i18n'
import { dohvatiKontrole, potpisaniUrloviFotoKontrola } from '@/services/kontrola'
import { normalizirajRegistraciju } from '@/services/anpr'
import { porukaGreskeBaze } from '@/services/parking'
import { online } from '@/services/mreza'
import { mojRed } from '@/services/red'
import { formatDatumVrijeme } from '@/utils/format'
import KontrolaDetailDialog from '@/components/KontrolaDetailDialog.vue'
import RedZaSlanje from '@/components/RedZaSlanje.vue'

const $q = useQuasar()
const { t } = useI18n()

const kontrole = ref([])
const fotoUrlovi = ref({})
const ucitavanje = ref(false)
const prikaziDetalje = ref(false)
const odabranaKontrola = ref(null)
const pretraga = ref('')
const odabraniStatus = ref('sve')

const filterOpcije = computed(() => [
  { value: 'sve', label: t('kontrola.filterSve'), color: 'primary' },
  { value: 'placeno', label: t('kontrola.placeno'), color: 'positive' },
  { value: 'kriva_zona', label: t('kontrola.krivaZona'), color: 'warning', textColor: 'dark' },
  { value: 'nije_placeno', label: t('kontrola.nijePlaceno'), color: 'negative' },
])

const statistika = computed(() => {
  const danasStr = new Date().toISOString().slice(0, 10)
  let danas = 0
  let prekrsaji = 0
  let dpk = 0
  for (const k of kontrole.value) {
    if (String(k.vrijeme_kontrole || '').startsWith(danasStr)) danas++
    if (k.status_naplate !== 'placeno') prekrsaji++
    if (k.dpk_izdana) dpk++
  }
  return { danas, ukupno: kontrole.value.length, prekrsaji, dpk }
})

const filtriraneKontrole = computed(() => {
  const qTekst = String(pretraga.value || '')
    .trim()
    .toLowerCase()
  const qNorm = normalizirajRegistraciju(pretraga.value || '')

  return kontrole.value.filter((k) => {
    if (odabraniStatus.value !== 'sve' && k.status_naplate !== odabraniStatus.value) {
      return false
    }
    if (!qTekst) return true
    const uTablici =
      (qNorm && (k.registracija_norm || '').includes(qNorm)) ||
      (k.registracija_unos || '').toLowerCase().includes(qTekst)
    const uNapomeni = (k.napomena || '').toLowerCase().includes(qTekst)
    const uZoni = (k.zona?.naziv || '').toLowerCase().includes(qTekst)
    return uTablici || uNapomeni || uZoni
  })
})

function bojaStatusa(status) {
  if (status === 'placeno') return 'positive'
  if (status === 'kriva_zona') return 'warning'
  return 'negative'
}

function tekstStatusa(status) {
  if (status === 'placeno') return t('kontrola.placeno')
  if (status === 'kriva_zona') return t('kontrola.krivaZona')
  return t('kontrola.nijePlaceno')
}

async function ucitaj() {
  if (!online.value) return
  ucitavanje.value = true
  try {
    const popis = await dohvatiKontrole()
    kontrole.value = popis
    const putanje = popis.map((k) => k.foto).filter(Boolean)
    if (putanje.length) {
      fotoUrlovi.value = await potpisaniUrloviFotoKontrola(putanje)
    }
  } catch (err) {
    $q.notify({ type: 'negative', message: porukaGreskeBaze(err, t) })
  } finally {
    ucitavanje.value = false
  }
}

onMounted(ucitaj)
watch([online, () => mojRed.value.length], ucitaj)

function otvori(k) {
  odabranaKontrola.value = k
  prikaziDetalje.value = true
}
</script>
