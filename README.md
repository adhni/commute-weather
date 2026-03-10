# Commute Weather Compare

A simple Streamlit app that compares commuting weather across global cities using the Open-Meteo API.

For a selected date, the app shows local 9:00 AM and 5:00 PM:

- Temperature
- UV index
- Temperature difference between morning and evening

It also includes side-by-side charts so you can compare commuting-in versus commuting-out conditions across cities.

## Features

- Streamlit UI
- Open-Meteo API only
- Local timezone handling per city via `timezone=auto`
- Global default city list with expanded Asia coverage
- Date picker for forecast comparison
- Tidy comparison table
- Temperature chart by city
- UV index chart by city
- Graceful handling of missing API values
- Clean function-based structure for future extension

## Default cities

The app includes cities across Australia, Asia, Europe, the Middle East, and the United States, including:

- Melbourne
- Sydney
- Jakarta
- Surabaya
- Singapore
- Bangkok
- Ho Chi Minh City
- Manila
- Kuala Lumpur
- Hong Kong
- Taipei
- Tokyo
- Seoul
- Mumbai
- Delhi
- Bengaluru
- Dubai
- London
- Paris
- New York
- Los Angeles

## How it works

For each selected city, the app:

1. Calls the Open-Meteo forecast API with `hourly=temperature_2m,uv_index`
2. Uses `timezone=auto` so the returned hourly timestamps are local to that city
3. Extracts the local `09:00` and `17:00` rows for the selected date
4. Builds a comparison table and two charts

This means each city is evaluated in its own local time, not in one shared timezone.

## Requirements

- macOS, Linux, or Windows
- Python 3.11 recommended
- `requests`, `pandas`, and `streamlit`

## Setup

If you have Homebrew on macOS and need Python 3.11:

```bash
brew install python@3.11
```

Create a virtual environment and install dependencies:

```bash
$(brew --prefix python@3.11)/bin/python3.11 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
```

## Run the app

```bash
./.venv/bin/streamlit run app.py
```

Streamlit should print a local URL such as:

```text
http://localhost:8501
```

## Project files

- `app.py` - Streamlit app and Open-Meteo integration
- `requirements.txt` - Python dependencies
- `.streamlit/config.toml` - Streamlit project settings

## Extend later

The app is structured so it can be extended with more hourly weather fields, such as:

- Rain
- Wind
- Apparent temperature

To add more fields later, update the hourly variable list and extend the extraction/display logic in `app.py`.
