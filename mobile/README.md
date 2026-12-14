# Мобильное приложение

Capacitor упаковывает интерфейс из `../frontend` в Android и iOS. Этот каталог расположен рядом с вебом и API. У него собственный список зависимостей и собственная сборка.

| Файл или каталог | Назначение |
| --- | --- |
| `capacitor.config.json` | Идентификатор приложения, настройки WebView и Firebase |
| `build-web.mjs` | Читает местный `.env` и собирает Vue в `dist` |
| `build-apk.mjs` | Запускает Gradle для debug APK |
| `android/`, `ios/` | Нативные проекты, которые создают команды `*:init` |

Интерфейс, фильтры и формы остаются в модулях `frontend/src/features`. Клиент FCM находится в `frontend/src/features/notifications/nativePush.js`, очередь и отправка находятся в `backend/app/features/push`.

## Подготовка

1. Установите Node.js 22.12 или новее. Для Android нужен Android Studio 2025.2.1 или новее с Android SDK API 36. Для Windows держите рабочую копию в пути без кириллицы, если Gradle отклоняет путь проекта.
2. Откройте API для телефона по HTTPS. Скопируйте `mobile/.env.example` в `mobile/.env`, задайте `VITE_API_URL=https://ваш-домен/api`. Это адрес API с точки зрения самого телефона.
3. В Firebase Console зарегистрируйте Android-приложение с ID из `capacitor.config.json` (`org.eventcalendar.app`, если вы его сохранили). Скачайте `google-services.json`. Для Android нужны устройство или эмулятор с Google Play services.
4. Включите в выбранном проекте Firebase Cloud Messaging API. Получите ключ сервисного аккаунта с правом отправки FCM и сохраните его как `backend/secrets/firebase.json`. У процесса API в контейнере (UID 10001) должно быть право чтения файла. В корневом `.env` задайте `FIREBASE_CREDENTIALS_FILE=/run/calendar-secrets/firebase.json` и примените через `docker compose up -d backend`. Ключ остаётся на сервере. `google-services.json` предназначен для Android-клиента.
5. Оставьте в `CORS_ORIGINS` значения `https://localhost,capacitor://localhost`. Они соответствуют источникам WebView для Android и iOS.

Дополнительные сведения есть в [требованиях Capacitor 8](https://capacitorjs.com/docs/v8/getting-started/environment-setup) и [руководстве Firebase для Android](https://firebase.google.com/docs/cloud-messaging/android/get-started).

## APK для Android

Из корня проекта:

```sh
npm --prefix frontend ci
npm --prefix mobile ci
cd mobile
npm run build
npm run android:init
```

Положите `google-services.json` в `mobile/android/app/`. Если SDK ещё не обнаруживается из терминала, один раз откройте проект через `npm run android:open` и дождитесь синхронизации Gradle. При запуске Gradle из терминала может потребоваться `JAVA_HOME` с путём к встроенному JDK Android Studio.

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
