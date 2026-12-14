import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import { LandingPage } from '@/pages/LandingPage'
import { PrijzenPage } from '@/pages/PrijzenPage'
import { MarketingFooter } from '@/components/marketing/Footer'

afterEach(cleanup)
it.each([PrijzenPage, LandingPage])('offers permanent free registration on public pages', Page => {
  const { container } = render(<Page />)
  expect(screen.getAllByRole('link', { name: /Maak een gratis account/i })[0]).toHaveAttribute('href', '/register')
  expect(container.textContent).toMatch(/volledig gratis/i)
  expect(container.textContent).not.toMatch(/proefperiode|maanden gratis|€\s*(6|14|25|39)\b/i)
})
it('does not offer an inactive newsletter subscription or fake social destinations', () => {
  const { container } = render(<MarketingFooter />)
  expect(container.querySelector('form')).toBeNull()
  expect(container.textContent).not.toMatch(/KvK/i)
  expect(container.querySelector('a[href="#"]')).toBeNull()
  expect(screen.getByText('info@zzpershub.nl')).toHaveAttribute('href', 'mailto:info@zzpershub.nl')
})
