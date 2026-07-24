import { useState } from 'react'
import './App.css'
import {
  type CurrentWeather,
  type GeoLocation,
  describeWeatherCode,
  formatLocationLabel,
  getCurrentWeather,
  searchLocations,
  weatherEmoji,
} from './api/weather'

interface SelectedWeather {
  location: GeoLocation
  weather: CurrentWeather
}

function App() {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<GeoLocation[]>([])
  const [selected, setSelected] = useState<SelectedWeather | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSearch(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    setSelected(null)
    setResults([])

    if (!query.trim()) return

    setLoading(true)
    try {
      const locations = await searchLocations(query)
      if (locations.length === 0) {
        setError(`No places found for “${query}”.`)
      } else {
        setResults(locations)
      }
    } catch {
      setError('Something went wrong while searching. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  async function handleSelect(location: GeoLocation) {
    setError(null)
    setResults([])
    setLoading(true)
    try {
      const weather = await getCurrentWeather(
        location.latitude,
        location.longitude,
      )
      setSelected({ location, weather })
    } catch {
      setError('Could not load the weather for that place. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app">
      <header className="hero">
        <h1>
          <span className="hero__emoji">⛅</span> Juvita Weather
        </h1>
        <p className="hero__subtitle">
          Search for any city to see the current conditions.
        </p>
      </header>

      <form className="search" onSubmit={handleSearch}>
        <input
          className="search__input"
          type="text"
          placeholder="Search for a city…"
          aria-label="City name"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button className="search__button" type="submit" disabled={loading}>
          {loading ? 'Loading…' : 'Search'}
        </button>
      </form>

      {error && <p className="message message--error">{error}</p>}

      {results.length > 0 && (
        <ul className="results">
          {results.map((location) => (
            <li key={location.id}>
              <button
                className="results__item"
                onClick={() => handleSelect(location)}
              >
                {formatLocationLabel(location)}
              </button>
            </li>
          ))}
        </ul>
      )}

      {selected && (
        <section className="weather-card" aria-live="polite">
          <div className="weather-card__location">
            {formatLocationLabel(selected.location)}
          </div>
          <div className="weather-card__emoji">
            {weatherEmoji(selected.weather.weatherCode, selected.weather.isDay)}
          </div>
          <div className="weather-card__temp">
            {Math.round(selected.weather.temperature)}°C
          </div>
          <div className="weather-card__desc">
            {describeWeatherCode(selected.weather.weatherCode)}
          </div>
          <div className="weather-card__meta">
            Wind {Math.round(selected.weather.windSpeed)} km/h ·{' '}
            {selected.weather.isDay ? 'Daytime' : 'Nighttime'}
          </div>
        </section>
      )}
    </div>
  )
}

export default App
