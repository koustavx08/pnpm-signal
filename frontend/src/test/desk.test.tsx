import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'vitest-axe'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './../App'
import data from './fixtures.json'

const json = (b: unknown) => Promise.resolve(new Response(JSON.stringify(b)))

function mockApi(analyze: () => Promise<Response>) {
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      if (url.startsWith('/api/analyze')) return analyze()
      if (url.startsWith('/api/forecast/scorecard')) return json({ backtest: {}, live_forecasts_logged: 0 })
      if (url.startsWith('/api/health')) return json(data.health)
      if (url.startsWith('/api/ledger/verify')) return json(data.verify)
      if (url.startsWith('/api/ledger')) return json(data.ledger)
      return json([])
    }),
  )
}

beforeEach(() => {
  vi.stubGlobal(
    'EventSource',
    class {
      addEventListener() {}
      close() {}
      onerror = null
    },
  )
  window.history.pushState({}, '', '/app')
})

describe('the desk', () => {
  it('shows an alert when the API cannot analyse', async () => {
    mockApi(() => Promise.resolve(new Response(JSON.stringify({ detail: 'market data unavailable' }), { status: 502 })))
    render(<App />)
    expect(await screen.findByRole('alert')).toHaveTextContent('market data unavailable')
  })

  it('renders every view from real response shapes and each is free of axe violations', async () => {
    mockApi(() => json(data.analysis))
    const user = userEvent.setup()
    const { container } = render(<App />)
    expect(screen.getByRole('heading', { level: 1, name: 'THE DESK' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('button', { name: /ledger intact/i })).toBeInTheDocument())
    const rules = { 'color-contrast': { enabled: false } }
    for (const name of [/^research$/i, /^portfolio$/i, /^kept out/i, /^ledger$/i, /^price watch$/i]) {
      await user.click(screen.getByRole('button', { name }))
      expect(screen.getByRole('button', { name })).toHaveAttribute('aria-current', 'page')
      expect(await axe(container, { rules })).toHaveNoViolations()
    }
  })
})
