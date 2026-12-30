<template>
  <!-- Dijalog s detaljima terenske kontrole (privatna fotografija preko signed URL, status, zona, DPK, ANPR, GPS) -->
  <q-dialog v-if="kontrola" v-model="prikazi">
    <q-card class="full-width" style="max-width: 460px">
      <q-img v-if="fotoUrl" :src="fotoUrl" ratio="4/3" />

      <q-card-section>
        <div class="row items-center justify-between q-mb-xs">
          <div class="tablica-oznaka">
            <span v-if="kontrola.karta?.drzava" class="tablica-oznaka__eu">
              {{ kontrola.karta.drzava }}
            </span>
            <span class="tablica-oznaka__tekst">{{ kontrola.registracija_unos }}</span>
          </div>
          <q-badge
            :color="bojaStatusa"
            :text-color="kontrola.status_naplate === 'kriva_zona' ? 'dark' : 'white'"
            :label="tekstStatusa"
          />
        </div>

        <div class="text-caption text-grey-7 q-mt-xs">
          {{ formatDatumVrijeme(kontrola.vrijeme_kontrole) }}
        </div>

        <div v-if="kontrola.zona" class="q-mt-sm">
          <strong>{{ $t('kontrola.zonaKontrolePrikaz') }}:</strong> {{ kontrola.zona.naziv }}
        </div>

        <div v-if="kontrola.karta" class="q-mt-xs">
          <div>
            <strong>{{ $t('karte.zona') }}:</strong> {{ kontrola.karta.zona?.naziv }}
          </div>
          <div>
            <strong>{{ $t('karte.vrijediDo') }}:</strong>
            {{ formatDatumVrijeme(kontrola.karta.vrijeme_isteka) }}
          </div>
        </div>

        <div v-if="kontrola.dpk_izdana" class="q-mt-sm">
          <q-badge color="deep-orange" class="q-pa-xs">
            {{ $t('kontrola.dpkOznaka') }}
            <span v-if="kontrola.dpk_iznos != null"> · {{ formatEuro(kontrola.dpk_iznos) }}</span>
          </q-badge>
        </div>

        <div v-if="kontrola.anpr_ocitano" class="row items-center q-gutter-xs q-mt-sm">
          <q-chip dense color="blue-1" text-color="primary" icon="smart_toy">
            {{
              $t('kontrola.anprOcitanoTekst', {
                reg: kontrola.anpr_ocitano,
                postotak: Math.round((kontrola.anpr_pouzdanost ?? 0) * 100),
              })
            }}
          </q-chip>
          <q-chip
            v-if="kontrola.rucno_ispravljeno"
            dense
            color="amber-2"
            text-color="dark"
            icon="edit"
          >
            {{ $t('kontrola.anprIspravljeno') }}
          </q-chip>
        </div>

        <p v-if="kontrola.napomena" class="q-mt-sm q-mb-none">{{ kontrola.napomena }}</p>

        <div v-if="kontrola.lat != null && kontrola.lng != null" class="q-mt-md q-gutter-y-xs">
          <div class="row items-center justify-between text-caption text-grey-7">
            <span>{{ $t('kontrola.lokacijaKontrole') }}</span>
            <span class="text-weight-medium">
              {{ formatKoordinate(kontrola.lat, kontrola.lng) }}
            </span>
          </div>
          <div class="row items-stretch q-col-gutter-xs">
            <div class="col-8">
              <q-btn
                unelevated
                color="primary"
                icon="place"
                no-caps
                class="full-width full-height"
                :label="$t('kontrola.prikaziNaKarti')"
                @click="otvoriNaKarti(kontrola.lat, kontrola.lng)"
              />
            </div>
            <div class="col-4">
              <q-btn
                outline
                color="primary"
                icon="content_copy"
                no-caps
                class="full-width full-height"
                :aria-label="$t('karte.kopirajKoordinate')"
                @click="kopirajKoordinate(kontrola.lat, kontrola.lng, $q, t)"
              />
            </div>
          </div>
        </div>
      </q-card-section>

      <q-separator />

      <q-card-actions align="right">
        <q-btn
          flat
          icon="share"
          color="primary"
          no-caps
          :label="$t('karte.podijeli')"
          @click="podijeli"
        />
        <q-btn
          flat
          icon="delete"
          color="negative"
          no-caps
          :disable="!online"
          :label="$t('opcenito.obrisi')"
          @click="obrisi"
        />
        <q-btn v-close-popup flat no-caps :label="$t('opcenito.zatvori')" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useQuasar } from 'quasar'
import { useI18n } from 'vue-i18n'
import { Share } from '@capacitor/share'
import { obrisiKontrolu, potpisaniUrlFotoKontrole } from '@/services/kontrola'
import {
  kartaUrl,
  formatKoordinate,
  otvoriNaKarti,
  kopirajKoordinate,
  porukaGreskeBaze,
} from '@/services/parking'
import { online } from '@/services/mreza'
import { formatDatumVrijeme, formatEuro } from '@/utils/format'

const $q = useQuasar()
const { t } = useI18n()

const prikazi = defineModel({ type: Boolean, default: false })
const props = defineProps({
  kontrola: { type: Object, default: null },
})
const emit = defineEmits(['obrisano'])

const fotoUrl = ref(null)

watch(
  () => props.kontrola?.foto,
  async (putanja) => {
    fotoUrl.value = null
    if (putanja) {
      fotoUrl.value = await potpisaniUrlFotoKontrole(putanja)
    }
  },
  { immediate: true },
)

const bojaStatusa = computed(() => {
  if (props.kontrola?.status_naplate === 'placeno') return 'positive'
  if (props.kontrola?.status_naplate === 'kriva_zona') return 'warning'
  return 'negative'
})

const tekstStatusa = computed(() => {
  if (props.kontrola?.status_naplate === 'placeno') return t('kontrola.placeno')
  if (props.kontrola?.status_naplate === 'kriva_zona') return t('kontrola.krivaZona')
  return t('kontrola.nijePlaceno')
})

async function podijeli() {
  const k = props.kontrola
  try {
    await Share.share({
      title: `${t('kontrola.naslov')} - ${k.registracija_unos}`,
      text: [
        `${k.registracija_unos} – ${tekstStatusa.value}`,
        formatDatumVrijeme(k.vrijeme_kontrole),
        k.zona ? `${t('kontrola.zonaKontrolePrikaz')}: ${k.zona.naziv}` : '',
        k.dpk_izdana
          ? `${t('kontrola.dpkOznaka')}${k.dpk_iznos != null ? ': ' + formatEuro(k.dpk_iznos) : ''}`
          : '',
        k.napomena || '',
        k.lat && k.lng ? kartaUrl(k.lat, k.lng) : '',
      ]
        .filter(Boolean)
        .join('\n'),
    })
  } catch {
    // korisnik je zatvorio dijeljenje
  }
}

function obrisi() {
  $q.dialog({
    title: t('opcenito.brisanje'),
    message: t('opcenito.potvrdaBrisanja', { naziv: props.kontrola.registracija_unos }),
    cancel: { label: t('opcenito.odustani'), flat: true },
    ok: { label: t('opcenito.obrisi'), color: 'negative' },
    persistent: true,
  }).onOk(async () => {
    try {
      await obrisiKontrolu(props.kontrola)
      prikazi.value = false
      $q.notify({ type: 'positive', message: t('opcenito.obrisano') })
      emit('obrisano')
    } catch (err) {
      $q.notify({ type: 'negative', message: porukaGreskeBaze(err, t) })
    }
  })
}
</script>
