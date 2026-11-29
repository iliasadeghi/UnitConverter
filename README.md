# Unit Converter

A modern desktop unit converter for Windows, built with Python and [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter).
It converts between 13 categories of units, including **live currency exchange rates**. It also keeps a
searchable history, lets you save favourite unit pairs, and supports light and dark mode.

## Features

- **13 categories**: Length, Mass, Temperature, Volume, Area, Speed, Time, Digital Storage (SI *and* binary:
  kB/MB/GB/TB and KiB/MiB/GiB/TiB), Energy, Pressure, Angle, Fuel Economy (mpg, L/100km, km/L) and Currency.
- **Live currency rates** from [open.er-api.com](https://open.er-api.com) (free, no API key). Rates are cached
  so the app keeps working offline, and the UI shows when they were last updated.
- **Dashboard** with a greeting and today's date, a *Quick Convert* card, clickable category cards, recent
  conversions, favourites, and statistics tiles.
- **Converter** with live results as you type, a swap button, *Copy result* (with a "Copied!" confirmation), a
  ☆ button to save the unit pair, and an *All units* table (click a row to convert to that unit).
- **Friendly validation**: empty input, invalid text and impossible values (such as below absolute zero, a
  negative length, or 0 L/100km) show an inline message instead of crashing.
- **History**: search, filter by category, delete single entries, *Clear all* (with confirmation), and export
  to CSV (opens correctly in Excel).
- **Favourites**: one click opens the pair in the Converter.
- **Settings** that apply immediately: Light/Dark/System mode, accent colour (blue, green, dark blue, and a
  custom *Sunset* theme), UI scaling 80–150%, decimal places, scientific notation, thousands separator,
  default category, live conversion on/off, history options, base currency, rate refresh, and reset to defaults.
- The UI never freezes: currency rates download on a background thread.

## Screenshots

> Taken from the app. Replace them with your own if you like.

| Dashboard | Converter (Currency) |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Converter](docs/screenshots/converter-currency.png) |

| Dark mode + Sunset theme | History |
|---|---|
| ![Dark mode](docs/screenshots/dark-sunset.png) | ![History](docs/screenshots/history.png) |

## Run from source

You need **Python 3.11 or newer** (built and tested with Python 3.14).

```powershell
cd unit_converter
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Run the tests:

```powershell
.venv\Scripts\python -m pytest
```

## Build the .exe

Double-click **`build.bat`**, or run it from a terminal:

```powershell
.\build.bat
```

The script will:

1. find Python 3.11+
2. create the `.venv` if needed
3. install `requirements.txt`
4. run the tests, and stop if any fail
5. run PyInstaller

The result is a single file: **`dist\UnitConverter.exe`** (about 23 MB). It runs on any 64-bit Windows 10/11
PC without Python installed.

The PyInstaller command it runs is:

```powershell
pyinstaller --noconfirm --clean --onefile --windowed --name UnitConverter --icon assets\icon.ico --collect-data customtkinter --add-data "assets;assets" main.py
```

`--collect-data customtkinter` bundles CustomTkinter's theme files. Without it, the exe crashes at start-up.
Inside the exe, `paths.resource_path()` uses `sys._MEIPASS` to find the bundled `assets` folder.

To regenerate the icon and the custom theme, run `.venv\Scripts\python tools\make_assets.py`.

## Where your data is stored

Settings, history, favourites and the currency cache are saved in **`%APPDATA%\UnitConverter\`**
(for example `C:\Users\<you>\AppData\Roaming\UnitConverter`), never next to the exe. You can open this
folder from *Settings → Data & reset → Open folder*. If something goes wrong, details are written to `error.log` there.

## Project structure

```
unit_converter/
├── main.py                  # entry point: python main.py
├── app.py                   # main window, sidebar navigation, background tasks, app-wide events
├── paths.py                 # resource_path() (works frozen + from source) and data_dir() (%APPDATA%)
├── core/                    # pure logic: no UI code, fully unit-tested
│   ├── units.py             # ALL unit definitions (add new units here)
│   ├── converter.py         # parse, validate, convert, format numbers
│   ├── currency.py          # download rates, JSON cache, offline fallback
│   ├── storage.py           # history + favourites (atomic JSON writes, CSV export)
│   └── settings.py          # settings defaults, validation, save, change notifications
├── pages/                   # one file per screen
│   ├── base.py              # BasePage: shared behaviour
│   ├── dashboard.py
│   ├── converter.py
│   ├── history.py
│   ├── favorites.py
│   └── settings.py
├── widgets/                 # reusable UI pieces
│   ├── conversion_form.py   # the input/units/result form (used by Dashboard and Converter)
│   ├── sidebar.py
│   ├── dialogs.py           # "Are you sure?" dialog
│   ├── icons.py             # colour emoji icons rendered with Pillow
│   └── style.py             # colours, fonts, card helper
├── assets/
│   ├── icon.ico / icon.png  # app icon
│   └── themes/sunset.json   # custom accent-colour theme
├── tools/make_assets.py     # generates the icon and the custom theme
├── tests/                   # pytest: conversions, round trips, temperature edges, currency, storage
├── docs/screenshots/
├── requirements.txt
├── build.bat
└── pytest.ini
```

## Adding a unit

Open `core/units.py` and add one line to the right category. The factor is "how many base units one of
this unit equals". For example, to add the *furlong* (201.168 m) to Length:

```python
Unit("Furlong", "fur", 201.168),
```

The dropdowns, the *All units* table and the round-trip tests pick it up automatically.

## How conversion works (in one paragraph)

Each category has a **base unit** (metre, kilogram, kelvin…). Converting *A → B* means *A → base → B*:
multiply by A's factor, then divide by B's factor. That way each category needs only one number per unit,
not one per pair of units. Temperature and fuel economy don't fit "multiply by a number" (temperature has an
offset, and L/100km is *inversely* proportional to km/L). Those units supply two small functions,
`to_base` and `from_base`, instead.
