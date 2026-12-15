# OneMapas ISO (APK)

App Android que roda uma ISO (x86) no celular, usando o emulador v86 de `iso-runner.html`.

1. Instale `OneMapasISO.apk` (permita "fontes desconhecidas").
2. Abra, escolha a `.iso` (baixe antes dos Releases) e toque em **Iniciar**.

Limites: precisa de internet na 1ª abertura (BIOS e emulador vêm do CDN jsdelivr); a ISO inteira é lida na memória, então ISOs grandes (centenas de MB) podem travar; é emulação, fica lenta.
Recompilar: `cd android && gradle assembleRelease` (precisa do Android SDK 34). A página é copiada de `iso-runner.html` na raiz.
