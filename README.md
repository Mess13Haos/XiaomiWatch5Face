# Xiaomi Watch 5 — Information Watch Face (WFF v2)

Декларативный циферблат для **Xiaomi Watch 5** (Wear OS 6, 1.54" AMOLED, 480×480).
Использует формат Watch Face Format v2, поддерживаемый в Wear OS 5+.

## Что отображается

| Элемент          | Источник данных                          | Язык        |
|------------------|------------------------------------------|-------------|
| Время (HH:MM:SS) | `DigitalClock` / `TimeText`              | Устройство  |
| Дата (ДД:ММ:ГГГГ)| `[DAY_Z]`, `[MONTH_Z]`, `[YEAR]`         | Устройство  |
| День недели      | `[DAY_OF_WEEK_F]`                        | Устройство  |
| Погода           | `[WEATHER.CONDITION_NAME]`, `[WEATHER.TEMPERATURE]` | Устройство |
| Шаги             | `[STEP_COUNT]`                           | — (число)   |
| Пульс            | `round([HEART_RATE])`                    | — (число)   |
| Батарея          | `[BATTERY_PERCENT]`                      | — (число)   |

**Язык полностью определяется языком устройства** — все данные, которые
платформа отдаёт строкой (день недели, название погодного условия, единица
температуры, AM/PM), берутся из системных источников и приходят уже на языке
часов. Статических подписей в коде циферблата нет.

### Почему в погоде нет города

Watch Face Format **не предоставляет источник данных с названием города или
геолокацией**. В `sourceType.xsd` для погоды есть только `CONDITION_NAME`,
`TEMPERATURE`, `TEMPERATURE_UNIT`, `TEMPERATURE_LOW/HIGH`,
`CHANCE_OF_PRECIPITATION`, `UV_INDEX`, `LAST_UPDATED` — локации среди них нет
(ни GPS, ни координат от телефона). У штатного циферблата Xiaomi города тоже
нет.

Статическая подпись города была удалена из `raw/watchface.xml`: она показывала
Москва для всех, кто живёт в другом месте, и при этом не имела отношения к
реальным данным о погоде. Теперь блок показывает только состояние погоды и
температуру — а их отдаёт платформа по данным телефона, то есть **по фактическому
местоположению пользователя**.

### Батарея: цвета, ширина и зарядка

**Ширина бара** следует уровню заряда. У фигур (`Rectangle`) атрибут `width`
имеет тип `dimensionType` — это целое число, выражения в нём запрещены, поэтому
менять ширину напрямую нельзя. Бар рисуется полной ширины 38 px, а
`<Transform target="scaleX" value="[BATTERY_PERCENT] * 0.01" />` на родительском
`Group` сжимает его; `pivotX="0"` закрепляет левый край, так что бар растёт
слева направо. Множитель `* 0.01` нужен, чтобы деление не стало целочисленным.

Текст процента вынесен **из** масштабируемой группы: иначе цифры сжимались бы
вместе с баром.

**Цвет** задаётся вложенными `Condition`, а не перечнем `Compare`-элементов:
`conditionElement.xsd` объявляет `Compare` с `maxOccurs="unbounded"`, но
рендер Wear OS на `blenny` вычисляет только первый `Compare`, а дальше сразу
`Default`. Плоская трёхветочная цепочка молча красила всё ниже 30 %. Вложенный
`Condition` входит в `_CompareChild`, поэтому переносимо:

| Заряд        | Цвет                |
|--------------|---------------------|
| 100–30 %     | зелёный `#ff22c55e` |
| 30–10 %      | жёлтый `#ffeab308`  |
| < 10 %       | красный `#ffff5a5f` |

Текст процента краснеет только ниже 10 %, поэтому ему хватает одного `Compare`.

Отдельный `Condition` по `[BATTERY_CHARGING_STATUS]` выводит молнию поверх
бара. `Animation` в WFF v2 привязывается только к `Transform`, поэтому мигание
сделано через `<Transform target="alpha" value="255 - 175 * ([SECOND] % 2)" />`:
каждую чётную секунду молния яркая, каждую нечётную — полупрозрачная.
Проверено на устройстве симуляцией `adb shell dumpsys battery set status 2`.

### Фон: звёздное небо

`Scene` имеет `backgroundColor="#ff050a15"` — тёмно-синий вместо чистого
чёрного. Поверх разложены ~60 звёзд `Ellipse` размером 1–3 px и семь более
ярких акцентных. Прозрачность зашита в ARGB-цвет (`#3c…`, `#28…`, `#5a…`),
потому что у `Fill` атрибута `alpha` нет.

Стоимость на AMOLED минимальна: ~100 светящихся субпикселей из 230 400, при этом
фон всё ещё близок к чёрному.

### Значок шагов

Абстрактные «точки» не читались, поэтому шаги обозначены двумя следами ступней
(`PartDraw name="steps_icon_left"` / `steps_icon_right`): подошва `Ellipse` плюс
три пальца. Наклон задан на `PartDraw` (`angle="-12"` / `angle="12"`), потому что
у `Ellipse` атрибута поворота нет.


## Структура проекта

```
XiaomiWatch5Face/
├── settings.gradle.kts                 # корневая сборка
├── gradle.properties
├── gradle/libs.versions.toml           # версия AGP
├── gradle/wrapper/gradle-wrapper.properties
├── watchface/
│   ├── build.gradle.kts                # namespace, compileSdk 36, minSdk 34
│   └── src/main/
│       ├── AndroidManifest.xml          # hasCode="false", WFF v2
│       └── res/
│           ├── raw/watchface.xml        # сам циферблат (WFF-сцена)
│           ├── xml/watch_face_info.xml  # превью + метаданные
│           ├── values/strings.xml       # название и категория
│           └── drawable/preview.png     # картинка в пикере циферблатов
└── tools/
    ├── wff_check.py                     # структурная проверка WFF v2
    ├── test_wff_check.py                # 9 негативных тестов
    └── make_preview.py                  # генерация preview.png
```

## Сборка

### Требования

1. **Android Studio** (Canary или Latest Stable) с установленным
   **Wear OS Emulator** или физическим устройством Wear OS.
2. JDK 17+ (входит в Android Studio).

### Команды

```bash
# через Gradle Wrapper (скачает нужную версию автоматически)
gradlew.bat :watchface:bundleAabDebug

# или из Android Studio
# Run → Run 'watchface'
```

Сгенерированный AAB-файл появится в:
`watchface/build/outputs/bundle/debug/watchface-debug.aab`

### Установка на устройство

```bash
# через adb (файл aab нужно преобразовать в APK или использовать bundletool)
bundletool build-apks --bundle=watchface/build/outputs/bundle/debug/watchface-debug.aab \
                       --output=out.apks
bundletool install-apks --apks=out.apks
```

Либо: запустить из Android Studio через Wear OS эмулятор.

## Проверка XML

```bash
# структурная проверка watchface.xml
python tools\wff_check.py watchface\src\main\res\raw\watchface.xml

# негативные тесты чекера (должно вывести "ALL CAUGHT")
python tools\test_wff_check.py
```

## WFF v2 — особенности

- `Rectangle` и `Ellipse` **не имеют** атрибутов `angle`/`pivotX`/`pivotY` —
  вращение задаётся на уровне родительского `PartDraw`.
- `PartText` принимает **ровно один** дочерний элемент `<Text>` —
  `Condition` внутри него запрещён; для условного текста используйте
  `Condition` на уровне `Group`/`Scene`.
- `Compare` внутри `Condition` не может быть пустым — требуется хотя бы один
  дочерний элемент.
- `isAutoSize` (авто-уменьшение шрифта под ширину блока) появился только в
  WFF v5. В v2 доступны только `maxLines` и `ellipsis`, поэтому ширина
  числовых колонок подбирается геометрией: колонки сдвинуты к центру, где у
  круга больше полезной ширины.
- Все источники данных (`[HEART_RATE]`, `[STEP_COUNT]` и т.д.) определены в
  официальном XSD Wear OS.


## Релизная сборка

Релизный циферблат собирается в каталоге проекта:

```bat
gradlew.bat :watchface:bundleRelease :watchface:assembleRelease
```

Артефакты:

| Файл | Назначение |
|------|------------|
| `watchface/build/outputs/bundle/release/watchface-release.aab` | загрузка в Google Play |
| `watchface/build/outputs/apk/release/watchface-release.apk` | ручная установка через `adb install -r` |

### Почему в build.gradle.kts стоят `enableKotlin = false` и `isMinifyEnabled = true`

Циферблат Watch Face Format не содержит кода (`android:hasCode="false"`), а
bundletool отвергает бандлы watch face с minSdk >= 33, в которых есть хоть
один dex-файл: `Watch face with minSdk >= 33 cannot have dex files`. AGP 9
по умолчанию включает Kotlin и кладёт в выходной пустой `classes.dex`.
`enableKotlin = false` убирает источник dex, а `isMinifyEnabled = true`
(R8 запускается и на пустом входе) гарантирует, что следов кода не останется
ни в APK, ни в AAB — ровно как в эталонных примерах Google. Релизный APK при
этом весит ~37 КБ вместо 2.4 МБ: весь объём debug-сборки давал именно
пустой dex.


## Подпись релиза

Релиз подписывается собственным ключом, а не debug-подписью: такое приложение
можно обновлять поверх существующей установки и опубликовать в Play Console.

Файлы подписи лежат в корне проекта и оба исключены из контроля версий
(см. `.gitignore`):

| Файл | Назначение |
|------|------------|
| `watchface-release.jks` | хранилище ключа: RSA 2048, самоподписанный сертификат, срок действия до 2054 г. |
| `keystore.properties` | `storeFile`, `storePassword`, `keyAlias`, `keyPassword` |

`watchface/build.gradle.kts` читает `keystore.properties` из корня проекта и
подставляет значения в `signingConfigs.create("release")`. Пароли нигде в
коде не зашиты — если файла нет, сборка не падает, но релизный APK
получается неподписанным.

Ключ создан 2026-12-05, повторно создавать **не** нужно:

```bat
keytool -genkeypair -v ^
  -keystore watchface-release.jks -alias watchface-release ^
  -keyalg RSA -keysize 2048 -validity 10000 ^
  -dname "CN=Xiaomi Watch 5 Face, OU=Development, O=WatchFace Dev, L=Moscow, ST=Moscow, C=RU"
```

Проверить подпись собранного APK:

```bat
"%ANDROID_HOME%\build-tools\36.0.0\apksigner.bat" verify --print-certs ^
    watchface\build\outputs\apk\release\watchface-release.apk
```

Отпечаток текущего ключа — он обязан совпадать у всех релизов, иначе
установка поверх существующей версии отклоняется с
`INSTALL_FAILED_UPDATE_INCOMPATIBLE`:

```
SHA-256: CF:97:72:B8:F2:7D:9C:5D:02:46:C3:52:E6:56:9C:EE:E8:79:7E:52:06:95:90:47:45:72:7D:FD:81:5E:18:62
SHA-1:   7C:D6:73:8C:38:E8:A9:2C:9A:9C:36:35:27:72:D8:78:D6:3B:A4:25
```

**Сохраните `watchface-release.jks` и пароли из `keystore.properties` в двух
местах вне этого компьютера.** Утрата ключа необратима: ни одну новую версию
циферблата нельзя будет установить поверх существующей, потому что Android
сверяет подпись пакета. Единственный выход — удалить приложение и потерять
статистику настроек, а у уже опубликованного в Play Console приложения ключ
не сменить.


Резервные копии `watchface-release.jks` и `keystore.properties` хранятся
вне этого репозитория и вне рабочего компьютера. В репозиторий они не
попадают намеренно - см. `.gitignore`.
