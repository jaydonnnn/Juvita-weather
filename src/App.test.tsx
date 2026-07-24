import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from './App'

const geocodingPayload = {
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
}

const forecastPayload = {
  current: {
    temperature_2m: 20.4,
    wind_speed_10m: 8,
    weather_code: 0,
    is_day: 1,
    time: '2026-07-24T15:00',
  },
}

function jsonResponse(payload: unknown): Response {
  return { ok: true, status: 200, json: async () => payload } as Response
}

describe('App', () => {
  beforeEach(() => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url.includes('geocoding-api')) return jsonResponse(geocodingPayload)
      return jsonResponse(forecastPayload)
    })
    vi.stubGlobal('fetch', fetchMock)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the title', () => {
    render(<App />)
    expect(
      screen.getByRole('heading', { name: /juvita weather/i }),
    ).toBeInTheDocument()
  })

  it('searches for a city and shows its current weather', async () => {
    const user = userEvent.setup()
    render(<App />)

    await user.type(screen.getByLabelText(/city name/i), 'Berlin')
    await user.click(screen.getByRole('button', { name: /search/i }))

    const result = await screen.findByRole('button', {
      name: /Berlin, Berlin, Germany/i,
    })
    await user.click(result)

    await waitFor(() => {
      expect(screen.getByText('20°C')).toBeInTheDocument()
    })
    expect(screen.getByText('Clear sky')).toBeInTheDocument()
  })
})
