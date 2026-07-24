// Thin client for the free Open-Meteo API (https://open-meteo.com/).
// No API key is required, which keeps local development friction-free.

const GEOCODING_URL = 'https://geocoding-api.open-meteo.com/v1/search'
const FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'

export interface GeoLocation {
  id: number
  name: string
  latitude: number
  longitude: number
  country?: string
  admin1?: string
}

export interface CurrentWeather {
  temperature: number
  windSpeed: number
  weatherCode: number
  isDay: boolean
  time: string
}

interface GeocodingResponse {
  results?: Array<{
    id: number
    name: string
    latitude: number
    longitude: number
    country?: string
    admin1?: string
  }>
}

interface ForecastResponse {
  current?: {
    temperature_2m: number
    wind_speed_10m: number
    weather_code: number
    is_day: number
    time: string
  }
}

/** Look up matching locations for a free-text query (e.g. "Berlin"). */
export async function searchLocations(
  query: string,
  fetchFn: typeof fetch = fetch,
): Promise<GeoLocation[]> {
  const trimmed = query.trim()
  if (!trimmed) return []

  const url = `${GEOCODING_URL}?name=${encodeURIComponent(trimmed)}&count=5&language=en&format=json`
  const response = await fetchFn(url)
  if (!response.ok) {
    throw new Error(`Geocoding request failed with status ${response.status}`)
  }

  const data = (await response.json()) as GeocodingResponse
  return (data.results ?? []).map((r) => ({
    id: r.id,
    name: r.name,
    latitude: r.latitude,
    longitude: r.longitude,
    country: r.country,
    admin1: r.admin1,
  }))
}

/** Fetch the current weather for a given latitude/longitude. */
export async function getCurrentWeather(
  latitude: number,
  longitude: number,
  fetchFn: typeof fetch = fetch,
): Promise<CurrentWeather> {
  const url =
    `${FORECAST_URL}?latitude=${latitude}&longitude=${longitude}` +
    `&current=temperature_2m,wind_speed_10m,weather_code,is_day`

  const response = await fetchFn(url)
  if (!response.ok) {
    throw new Error(`Forecast request failed with status ${response.status}`)
  }

  const data = (await response.json()) as ForecastResponse
  if (!data.current) {
    throw new Error('Forecast response did not include current weather')
  }

  return {
    temperature: data.current.temperature_2m,
    windSpeed: data.current.wind_speed_10m,
    weatherCode: data.current.weather_code,
    isDay: data.current.is_day === 1,
    time: data.current.time,
  }
}

// WMO weather interpretation codes -> human readable descriptions.
const WEATHER_DESCRIPTIONS: Record<number, string> = {
  0: 'Clear sky',
  1: 'Mainly clear',
  2: 'Partly cloudy',
  3: 'Overcast',
  45: 'Fog',
  48: 'Depositing rime fog',
  51: 'Light drizzle',
  53: 'Moderate drizzle',
  55: 'Dense drizzle',
  56: 'Light freezing drizzle',
  57: 'Dense freezing drizzle',
  61: 'Slight rain',
  63: 'Moderate rain',
  65: 'Heavy rain',
  66: 'Light freezing rain',
  67: 'Heavy freezing rain',
  71: 'Slight snow',
  73: 'Moderate snow',
  75: 'Heavy snow',
  77: 'Snow grains',
  80: 'Slight rain showers',
  81: 'Moderate rain showers',
  82: 'Violent rain showers',
  85: 'Slight snow showers',
  86: 'Heavy snow showers',
  95: 'Thunderstorm',
  96: 'Thunderstorm with slight hail',
  99: 'Thunderstorm with heavy hail',
}

export function describeWeatherCode(code: number): string {
  return WEATHER_DESCRIPTIONS[code] ?? 'Unknown conditions'
}

export function weatherEmoji(code: number, isDay = true): string {
  if (code === 0) return isDay ? '☀️' : '🌙'
  if (code <= 2) return isDay ? '🌤️' : '☁️'
  if (code === 3) return '☁️'
  if (code <= 48) return '🌫️'
  if (code <= 57) return '🌦️'
  if (code <= 67) return '🌧️'
  if (code <= 77) return '❄️'
  if (code <= 82) return '🌧️'
  if (code <= 86) return '🌨️'
  return '⛈️'
}

export function formatLocationLabel(location: GeoLocation): string {
  return [location.name, location.admin1, location.country]
    .filter(Boolean)
    .join(', ')
}
