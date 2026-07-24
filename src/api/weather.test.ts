import { describe, expect, it, vi } from 'vitest'
import {
  describeWeatherCode,
  formatLocationLabel,
  getCurrentWeather,
  searchLocations,
  weatherEmoji,
} from './weather'

function mockFetch(payload: unknown, ok = true, status = 200): typeof fetch {
  return vi.fn(async () =>
    ({
      ok,
      status,
      json: async () => payload,
    }) as Response,
  ) as unknown as typeof fetch
}

describe('searchLocations', () => {
  it('returns an empty list for a blank query without calling fetch', async () => {
    const fetchFn = mockFetch({})
    const results = await searchLocations('   ', fetchFn)
    expect(results).toEqual([])
    expect(fetchFn).not.toHaveBeenCalled()
  })

  it('maps geocoding results into GeoLocation objects', async () => {
    const fetchFn = mockFetch({
      results: [
        {
          id: 1,
          name: 'Berlin',
          latitude: 52.52,
          longitude: 13.41,
          country: 'Germany',
          admin1: 'Berlin',
        },
      ],
    })
    const results = await searchLocations('Berlin', fetchFn)
    expect(results).toHaveLength(1)
    expect(results[0]).toMatchObject({ name: 'Berlin', latitude: 52.52 })
  })

  it('throws when the geocoding request fails', async () => {
    const fetchFn = mockFetch({}, false, 500)
    await expect(searchLocations('Berlin', fetchFn)).rejects.toThrow(
      /status 500/,
    )
  })
})

describe('getCurrentWeather', () => {
  it('parses the current weather payload', async () => {
    const fetchFn = mockFetch({
      current: {
        temperature_2m: 21.3,
        wind_speed_10m: 5.5,
        weather_code: 0,
        is_day: 1,
        time: '2026-07-24T15:00',
      },
    })
    const weather = await getCurrentWeather(52.52, 13.41, fetchFn)
    expect(weather).toEqual({
      temperature: 21.3,
      windSpeed: 5.5,
      weatherCode: 0,
      isDay: true,
      time: '2026-07-24T15:00',
    })
  })

  it('throws when current data is missing', async () => {
    const fetchFn = mockFetch({})
    await expect(getCurrentWeather(0, 0, fetchFn)).rejects.toThrow(
      /did not include current weather/,
    )
  })
})

describe('helpers', () => {
  it('describes known and unknown weather codes', () => {
    expect(describeWeatherCode(0)).toBe('Clear sky')
    expect(describeWeatherCode(1234)).toBe('Unknown conditions')
  })

  it('picks day/night emoji for clear sky', () => {
    expect(weatherEmoji(0, true)).toBe('☀️')
    expect(weatherEmoji(0, false)).toBe('🌙')
  })

  it('formats a location label from parts', () => {
    expect(
      formatLocationLabel({
        id: 1,
        name: 'Paris',
        latitude: 0,
        longitude: 0,
        admin1: 'Île-de-France',
        country: 'France',
      }),
    ).toBe('Paris, Île-de-France, France')
  })
})
