import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { axe } from 'vitest-axe'
import TipCheck from '../components/TipCheck'

describe('tip checker', () => {
  it('shows the verdict with the warning, accessibly', async () => {
    const body = { verdict: 'hype', warnings: ['hype/pump language'], claims: [] }
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response(JSON.stringify(body)))),
    )
    const user = userEvent.setup()
    const { container } = render(<TipCheck />)
    await user.type(screen.getByLabelText('The tip'), 'sure shot')
    await user.click(screen.getByRole('button', { name: 'Check this tip' }))
    expect(await screen.findByRole('heading', { name: 'Treat as hype' })).toBeInTheDocument()
    expect(await axe(container, { rules: { 'color-contrast': { enabled: false } } })).toHaveNoViolations()
  })
})
