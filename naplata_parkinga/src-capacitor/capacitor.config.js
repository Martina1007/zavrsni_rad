const { defineCapacitorConfig } = require('@quasar/app-vite/capacitor')

module.exports = defineCapacitorConfig({
  appId: 'hr.veleri.naplataparkinga.anpr',
  appName: 'Naplata Parkinga ANPR',
  server: {
    androidScheme: 'http',
    cleartext: true,
  },
})
