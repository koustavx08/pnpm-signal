import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { axe } from 'vitest-axe'
import Docs from '../components/Docs'

const rules = { 'color-contrast': { enabled: false } }

describe('docs', () => {
  it('gives post-quantum signing its own section', async () => {
    const { container } = render(<Docs go={() => () => {}} />)
    expect(screen.getByRole('heading', { level: 2, name: /post-quantum signing/i })).toBeInTheDocument()
    expect(await axe(container, { rules })).toHaveNoViolations()
  }, 20_000)
})
