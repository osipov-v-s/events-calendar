# Мобильное приложение

Capacitor упаковывает интерфейс из `../frontend` в Android и iOS. Этот каталог расположен рядом с вебом и API. У него собственный список зависимостей и собственная сборка.

Вход, календарь, настройки и отчёты работают через запросы к FastAPI. Сервер запускается отдельно. В основной сборке адрес из `mobile/.env` входит в APK. Если меняется домен или путь API, пересоберите APK. Если сервер переехал, а HTTPS-адрес остался прежним, достаточно обновить DNS или прокси.

| Файл или каталог | Назначение |
| --- | --- |
| `capacitor.config.json` | Идентификатор приложения, настройки WebView и Firebase |
| `build-web.mjs` | Читает местный `.env` и собирает Vue в `dist` |
| `build-apk.mjs` | Запускает Gradle для debug APK. Для тестов готовит отдельный Android-проект |
| `test-android/` | Раздельные настройки Android для локального API через USB и для HTTPS |
| `android/`, `ios/` | Нативные проекты, которые создают команды `*:init` |

Интерфейс, фильтры и формы остаются в модулях `frontend/src/features`. Клиент FCM находится в `frontend/src/features/notifications/nativePush.js`, очередь и отправка находятся в `backend/app/features/push`.

## Журнал

Раздел «Журнал» использует общую с сайтом сессию и маршруты `/api/journal`. Для работы обновите backend и пересоберите APK. Уведомления о замечаниях отображаются в колокольчике при открытом приложении. Вложения календаря и выгрузки XLSX, PDF и XLS передаются в системное меню отправки файлов. По умолчанию журнал сохраняется в XLSX. Сначала обновите API и веб-сервис. Затем пересоберите APK или iOS с прежним адресом API. Дополнительные напоминания о сегодняшних событиях используют существующую регистрацию Firebase. Без Firebase остаётся колокольчик в приложении.

После обновления API пересоберите приложение. Старые версии показывают ручную отметку явки, которую сервер больше не принимает. Теперь явка рассчитывается по ответам «Приду». Дополнительные разрешения на телефоне не нужны.

## Тестовый APK на Windows

Тестовая сборка работает с локальным FastAPI через USB или эмулятор. В ней доступны вход, календарь, экран администратора, логотип, отчёты и колокольчик. Системные push проверяются в отдельной сборке с Firebase. Тестовое приложение имеет ID `org.eventcalendar.app.test` и устанавливается рядом с основной версией.

### 1. Подготовьте Android SDK

Установите Node.js **22.12 или новее**, Android Studio **2025.2.1 или новее** и JDK **21**. Можно использовать встроенный JDK Android Studio. В **Tools → SDK Manager** установите Android SDK Platform 36, Android SDK Build-Tools **35.0.0** и Android SDK Platform-Tools. Уточните путь к SDK в поле **Android SDK Location**.

В PowerShell задайте пути для этой сессии. Подставьте свою папку Android Studio и SDK, если пути отличаются.

```powershell
$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:ANDROID_HOME\platform-tools\adb.exe" version
```

См. [требования Capacitor 8](https://capacitorjs.com/docs/v8/getting-started/environment-setup), [совместимость Android Gradle Plugin](https://developer.android.com/build/releases/agp-8-13-0-release-notes#compatibility) и [инструкцию по SDK Manager](https://developer.android.com/tools/sdkmanager).

### 2. Подготовьте исходники и зависимости

На Windows используйте путь к Android-проекту без кириллицы. Например, скопируйте исходники из `D:\CODEX\КалендарьМероприятий` в `D:\calendar-build`. Выполните команды из **исходного** корня проекта:

```powershell
$buildRoot = 'D:\calendar-build'
robocopy .\frontend "$buildRoot\frontend" /E /XD node_modules dist /XF .env ".env.*"
robocopy .\mobile "$buildRoot\mobile" /E /XD node_modules dist android ios .android-test .android-online output /XF .env ".env.*"
Copy-Item .\mobile\.env.example "$buildRoot\mobile\.env.example"
Set-Location $buildRoot
```

В выбранном корне должны быть `frontend/package.json` и `mobile/package.json` с соответствующими `package-lock.json`. Запустите установку в обоих проектах:

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix mobile ci
```

При ошибке `EPERM: unlink ... esbuild.exe` или блокировке файла Rollup остановите Vite через **Ctrl+C** в терминале, где выполняется `npm run dev`, и повторите `npm.cmd --prefix frontend ci`. До успешной установки Vite может отсутствовать из-за прерванной переустановки. Ошибка `EUSAGE` обычно указывает на запуск `npm ci` в папке без lock-файла. В корне этого репозитория собственного npm-проекта нет, там используются команды с `--prefix`. [Как работает npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci)

### 3. Соберите APK

Из выбранного корня, где лежат `mobile` и `frontend`:

```powershell
npm.cmd --prefix mobile run apk:test
```

Команда соберёт веб-интерфейс, создаст Gradle-проект в `mobile/.android-test` и сохранит APK в `mobile/output/calendar-test-debug.apk`. Для этой команды Firebase и файл `mobile/.env` не нужны. Первый запуск Gradle загружает зависимости. При сообщении `SDK location not found` проверьте `ANDROID_HOME`. При ошибке о лицензиях SDK откройте SDK Manager, установите указанный пакет и примите предложенную лицензию.

### 4. Запустите API и подключите телефон

В отдельном терминале перейдите в `backend` **исходного** проекта. Если локальная база ещё не подготовлена, выполните `python -m pip install -r requirements.txt`, затем `python -m app.demo`. Эта команда покажет данные входа. Запустите API:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Проверьте, что отвечает [GET /api/health](http://127.0.0.1:8000/api/health). Включите отладку по USB на телефоне, подключите его и подтвердите запрос на экране. Из корня с собранным APK выполните:

```powershell
$adb = "$env:ANDROID_HOME\platform-tools\adb.exe"
& $adb devices
& $adb reverse tcp:8000 tcp:8000
& $adb install -r .\mobile\output\calendar-test-debug.apk
```

В списке устройств статус должен быть `device`. При `unauthorized` разблокируйте телефон и подтвердите отладку. Если подключено несколько устройств, добавьте `-s СЕРИЙНЫЙ_НОМЕР` после `$adb`. Откройте **«Календарь (тест)»** на телефоне. После переподключения повторите `adb reverse`. Для Compose на порту 8080 используйте `adb reverse tcp:8000 tcp:8080`. [Переадресация через ADB](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server#set_up_reverse_port_forwarding_with_adb)

Если после пересборки на другом компьютере появляется `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, установленные и новые debug APK подписаны разными ключами. Удалите с телефона приложение **«Календарь (тест)»**, затем установите новый файл и войдите снова.

## APK для рабочего сервера без Firebase

Подготовьте SDK и зависимости по шагам 1 и 2. В корне сборки создайте файл `mobile/.env` со строкой `VITE_API_URL=https://calendar.edu-digital.su/api`. Файл не попадает в Git. Если он уже настроен в исходном проекте, скопируйте его в папку `mobile` сборки.

```powershell
npm.cmd --prefix mobile run apk:online
```

Установите `mobile/output/calendar-online-debug.apk` на телефон. «Календарь (онлайн)» подключается к API напрямую через Интернет. USB и `adb reverse` для работы не требуются. У приложения отдельный ID `org.eventcalendar.app.online` и своя сессия. В этой сборке работает колокольчик внутри приложения. Для системных push используйте сборку с Firebase.

## Сборка с HTTPS и Firebase

1. Подготовьте Android SDK и зависимости по шагам 1 и 2 выше.
2. Откройте API для телефона по HTTPS. Скопируйте `mobile/.env.example` в `mobile/.env`, задайте `VITE_API_URL=https://ваш-домен/api`. Это адрес API с точки зрения самого телефона.
3. В Firebase Console зарегистрируйте Android-приложение с ID из `capacitor.config.json` (`org.eventcalendar.app`, если вы его сохранили). Скачайте `google-services.json`. Для Android нужны устройство или эмулятор с Google Play services.
4. Включите в выбранном проекте Firebase Cloud Messaging API. Получите ключ сервисного аккаунта с правом отправки FCM и сохраните его как `backend/secrets/firebase.json`. У процесса API в контейнере (UID 10001) должно быть право чтения файла. В корневом `.env` задайте `FIREBASE_CREDENTIALS_FILE=/run/calendar-secrets/firebase.json` и примените через `docker compose up -d backend`. Ключ остаётся на сервере. `google-services.json` предназначен для Android-клиента.
5. Оставьте в `CORS_ORIGINS` значения `https://localhost,capacitor://localhost`. Они соответствуют источникам WebView для Android и iOS.

Дополнительные сведения есть в [требованиях Capacitor 8](https://capacitorjs.com/docs/v8/getting-started/environment-setup) и [руководстве Firebase для Android](https://firebase.google.com/docs/cloud-messaging/android/get-started).

### APK для Android с Firebase

Из корня проекта:

```sh
cd mobile
npm run build
npm run android:init
```

Положите `google-services.json` в `mobile/android/app/`. Инициализация Android нужна один раз. Если SDK ещё не обнаруживается из терминала, откройте проект через `npm run android:open` и дождитесь синхронизации Gradle.

```sh
npm run apk
```

Файл появится по пути `mobile/android/app/build/outputs/apk/debug/app-debug.apk`. После правок повторяйте `npm run apk`. Для подписанного APK или AAB запустите `npm run android:sync`, откройте проект и выберите **Build → Generate Signed App Bundle or APK**. Храните ключ подписи отдельно.

## iOS

Сборка выполняется на macOS с Xcode 26 и подписью Apple. Выполните установку зависимостей и `npm run build` как для Android, затем запустите `npm run ios:init` и `npm run ios:open`. Используйте проект с Swift Package Manager. При необходимости явно выберите его командой `npx cap add ios --packagemanager SPM` при создании нового проекта.

Добавьте iOS-приложение с тем же bundle ID в Firebase. Включите capability **Push Notifications** в Xcode, загрузите ключ APNs в Firebase, добавьте `GoogleService-Info.plist` в таргет и внесите обработчики в `AppDelegate.swift` по [инструкции Capawesome для iOS](https://capawesome.io/docs/sdks/capacitor/firebase/cloud-messaging/#ios). Для функции «Поделиться PDF» добавьте в таргет [манифест приватности Filesystem](https://capacitorjs.com/docs/v8/apis/filesystem#apple-privacy-manifest-requirements). После правок запускайте `npm run ios:sync`. Сборку для распространения создавайте через **Product → Archive** в Xcode.

## Как проверить push

1. Войдите на телефоне под пользователем и разрешите уведомления. Если доступ был отклонён, разрешите его в настройках телефона и снова откройте приложение. На Android для появления баннера разрешите всплытие у канала «Назначения на мероприятия».
2. Сверните приложение. Через браузер создайте мероприятие с этим человеком в роли ответственного или соорганизатора.
3. Нажмите системное уведомление. Приложение должно открыть нужную неделю с фильтром «Со мной» и карточкой мероприятия. По истечении JWT приложение сначала предложит войти.
4. Повторите с открытым приложением. Появится баннер внутри него, а в колокольчике отобразится новое назначение.
