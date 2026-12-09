import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Feed from '../components/Feed'
import ForecastChart from '../components/ForecastChart'
import PriceChart from '../components/PriceChart'
import Sidebar from '../components/Sidebar'
import { thesis } from './fixtures'

afterEach(() => vi.unstubAllGlobals())

const reply = (body: unknown, status = 200) => vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status })))

describe('desk panels', () => {
  it('states the forecast in plain words with its range', () => {
    render(<ForecastChart th={thesis({ probability: 0.48, prior: 0.54, adjustment: -0.06 })} />)
    expect(screen.getByText('Too close to call')).toBeInTheDocument()
    expect(screen.getByText(/48% chance that Tata Consultancy Services/)).toBeInTheDocument()
    expect(screen.getByText('+4.0 points')).toBeInTheDocument()
    expect(screen.getByText('−6.0 points')).toBeInTheDocument()
  })

  it('shows the last close and switches the chart range', async () => {
    const series = { ticker: 'TCS.NS', source: 'synthetic-demo', dates: ['d1', 'd2'], close: [100, 110], index: [50, 50] }
    vi.stubGlobal('fetch', reply(series))
    render(<PriceChart ticker="TCS.NS" />)
    expect((await screen.findAllByText('₹110.00')).length).toBeGreaterThan(0)
    expect(screen.getByText(/demo data/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '1Y' }))
    expect(screen.getByRole('button', { name: '1Y' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('hides sidebar content when closed', () => {
    render(
      <Sidebar side="left" label="Stocks" open={false} onToggle={() => {}}>
        <p>inside</p>
      </Sidebar>,
    )
    expect(screen.getByRole('button', { name: /stocks/i })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.getByText('inside')).not.toBeVisible()
  })

  it('reports a failed scenario to the reader', async () => {
    vi.stubGlobal('fetch', reply({ detail: 'rate limit reached' }, 429))
    render(<Feed busy={false} onIngested={() => {}} onRerun={() => {}} last={null} />)
    await userEvent.click(screen.getByRole('button', { name: /fraud rumour/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('rate limit reached')
  })
})
