import { readFileSync } from 'node:fs'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeAll, describe, expect, it } from 'vitest'
import { axe } from 'vitest-axe'
import Signing from '../components/Signing'
import { load } from '../pqc'

beforeAll(async () => {
  await load(() => Promise.resolve(new Uint8Array(readFileSync('public/dilithium.wasm'))))
})

const rules = { 'color-contrast': { enabled: false } }

describe('the signing demo', () => {
  it('verifies what was signed and rejects an edit', async () => {
    const user = userEvent.setup()
    const { container } = render(<Signing onDocs={() => {}} />)
    await user.click(screen.getByRole('button', { name: 'Sign this bet' }))
    expect(await screen.findByText(/^Verified/)).toBeInTheDocument()
    await user.type(screen.getByLabelText('Amount in rupees'), '9')
    expect(await screen.findByText(/^Rejected/)).toBeInTheDocument()
    expect(await axe(container, { rules })).toHaveNoViolations()
  })
})
