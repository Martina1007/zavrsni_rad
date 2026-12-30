<template>
  <q-page padding>
    <div class="sadrzaj-stranice q-gutter-y-md">
      <div class="row items-center">
        <div class="text-h6 text-weight-bold col">{{ $t('vozila.naslov') }}</div>
        <q-btn
          color="primary"
          icon="add"
          no-caps
          :label="$t('opcenito.dodaj')"
          @click="otvoriDodavanje"
        />
      </div>

      <q-list v-if="vozila.length" bordered separator class="kartica-mob">
        <q-item v-for="v in vozila" :key="v.id">
          <q-item-section>
            <div>
              <div class="tablica-oznaka">
                <span class="tablica-oznaka__eu">{{ v.drzava || 'HR' }}</span>
                <span class="tablica-oznaka__tekst">{{ v.registracija }}</span>
              </div>
            </div>
            <q-item-label v-if="v.opis" caption class="q-mt-xs">{{ v.opis }}</q-item-label>
          </q-item-section>

          <q-item-section side>
            <div class="row items-center no-wrap">
              <q-btn
                flat
                round
                dense
                :icon="postavke.zadanaRegistracija === v.registracija ? 'star' : 'star_border'"
                color="accent"
                @click="postaviZadano(v)"
              >
                <q-tooltip>{{ $t('vozila.postaviZadano') }}</q-tooltip>
              </q-btn>
              <q-btn flat round dense icon="delete" color="negative" @click="obrisi(v)" />
            </div>
          </q-item-section>
        </q-item>
      </q-list>
      <p v-else-if="!ucitavanje" class="text-grey-7">{{ $t('vozila.nemaVozila') }}</p>
    </div>

    <!-- Dijalog za dodavanje novog vozila -->
    <q-dialog v-model="prikaziFormu">
      <q-card class="full-width" style="max-width: 420px">
        <q-form @submit="spremi">
          <q-card-section>
            <div class="text-h6">{{ $t('vozila.novoVozilo') }}</div>
          </q-card-section>
          <q-card-section class="q-gutter-y-sm">
            <q-select
              v-model="novaDrzava"
              :options="filtriraneDrzave"
              option-value="value"
              option-label="label"
              emit-value
              map-options
              use-input
              fill-input
              hide-selected
              input-debounce="0"
              outlined
              dense
              :label="$t('plati.drzava')"
              @filter="filtrirajDrzave"
            >
              <template #prepend><q-icon name="flag" color="primary" /></template>
            </q-select>

            <q-input
              v-model="novaRegistracija"
              :label="$t('plati.registracija')"
              outlined
              autofocus
              maxlength="20"
              input-class="text-uppercase text-weight-bold"
              :rules="[
                (v) => !!v?.trim() || $t('greske.obavezno'),
                (v) => normalizirajRegistraciju(v).length >= 3 || $t('greske.neispravnaTablica'),
              ]"
              @update:model-value="(v) => (novaRegistracija = urediUnosRegistracije(v))"
            />
            <q-input v-model="noviOpis" :label="$t('vozila.opis')" outlined maxlength="80" />
          </q-card-section>
          <q-card-actions align="right">
            <q-btn v-close-popup flat no-caps :label="$t('opcenito.odustani')" />
            <q-btn
              type="submit"
              color="primary"
              no-caps
              :label="$t('opcenito.spremi')"
              :loading="spremanje"
            />
          </q-card-actions>
        </q-form>
      </q-card>
    </q-dialog>
  </q-page>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useQuasar } from 'quasar'
import { useI18n } from 'vue-i18n'
import { dohvatiMojaVozila, dodajVozilo, obrisiVozilo, porukaGreskeBaze } from '@/services/parking'
import { normalizirajRegistraciju, urediUnosRegistracije } from '@/services/anpr'
import { postavke } from '@/services/postavke'
import { dohvatiOpcijeDrzava } from '@/utils/drzave'

const $q = useQuasar()
const { t, locale } = useI18n()

const vozila = ref([])
const ucitavanje = ref(false)
const prikaziFormu = ref(false)
const novaDrzava = ref('HR')
const novaRegistracija = ref('')
const noviOpis = ref('')
const spremanje = ref(false)

const sveDrzave = computed(() => dohvatiOpcijeDrzava(locale.value))
const upitDrzave = ref('')
const filtriraneDrzave = computed(() => {
  const q = upitDrzave.value.trim().toLowerCase()
  if (!q) return sveDrzave.value
  return sveDrzave.value.filter(
    (d) => d.kod.toLowerCase().includes(q) || d.naziv.toLowerCase().includes(q),
  )
})

function filtrirajDrzave(val, update) {
  update(() => {
    upitDrzave.value = val
  })
}

async function ucitaj() {
  ucitavanje.value = true
  try {
    vozila.value = await dohvatiMojaVozila()
  } catch (err) {
    $q.notify({ type: 'negative', message: porukaGreskeBaze(err, t) })
  } finally {
    ucitavanje.value = false
  }
}

onMounted(ucitaj)

function otvoriDodavanje() {
  novaDrzava.value = postavke.zadanaDrzava || 'HR'
  novaRegistracija.value = ''
  noviOpis.value = ''
  upitDrzave.value = ''
  prikaziFormu.value = true
}

function postaviZadano(v) {
  postavke.zadanaRegistracija = v.registracija
  postavke.zadanaDrzava = v.drzava || 'HR'
  $q.notify({ type: 'positive', message: t('vozila.zadanoPostavljeno', { reg: v.registracija }) })
}

async function spremi() {
  spremanje.value = true
  try {
    await dodajVozilo(novaRegistracija.value, noviOpis.value, novaDrzava.value)
    prikaziFormu.value = false
    $q.notify({ type: 'positive', message: t('opcenito.spremljeno') })
    await ucitaj()
  } catch (err) {
    $q.notify({ type: 'negative', message: porukaGreskeBaze(err, t) })
  } finally {
    spremanje.value = false
  }
}

function obrisi(v) {
  $q.dialog({
    title: t('opcenito.brisanje'),
    message: t('opcenito.potvrdaBrisanja', { naziv: v.registracija }),
    cancel: { label: t('opcenito.odustani'), flat: true },
    ok: { label: t('opcenito.obrisi'), color: 'negative' },
    persistent: true,
  }).onOk(async () => {
    try {
      await obrisiVozilo(v.id)
      $q.notify({ type: 'positive', message: t('opcenito.obrisano') })
      await ucitaj()
    } catch (err) {
      $q.notify({ type: 'negative', message: porukaGreskeBaze(err, t) })
    }
  })
}
</script>
