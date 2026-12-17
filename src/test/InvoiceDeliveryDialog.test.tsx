import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { useState } from 'react'
import { InvoiceDeliveryDialog, canEmailInvoice } from '@/components/InvoiceDeliveryDialog'
import { zzpApi, type ZZPInvoice, type ZZPCustomer } from '@/lib/api'
import { ApiHttpError } from '@/lib/errors'

vi.mock('@/lib/api', () => ({
  zzpApi: { customers: { update: vi.fn() }, invoices: { sendEmail: vi.fn() } },
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn() } }))

const invoice = {
  id: 'invoice-1', invoice_number: 'INV-1', customer_id: 'c1', customer_name: 'Studio',
  status: 'draft', total_cents: 2419, updated_at: '2026-12-17T10:00:00Z',
} as ZZPInvoice
const recipient = { id: 'c1', name: 'Studio', email: 'studio@example.com' } as ZZPCustomer
const onSent = vi.fn()
const onClose = vi.fn()
function Review({ initial = recipient, data = invoice }) {
  const [customer, setCustomer] = useState(initial)
  return <InvoiceDeliveryDialog invoice={data} customer={customer} justSaved={false}
    onCustomerSaved={setCustomer} onSent={onSent} onClose={onClose} />
}

beforeEach(() => { vi.clearAllMocks() })

it('saves a missing address independently and sends only on explicit confirmation', async () => {
  vi.mocked(zzpApi.customers.update).mockResolvedValue(recipient)
  vi.mocked(zzpApi.invoices.sendEmail).mockResolvedValue({ ...invoice, status: 'sent' })
  render(<Review initial={{ ...recipient, email: '' }} />)
  const button = screen.getByRole('button', { name: 'Nu verzenden' })
  expect(button).toBeDisabled()
  fireEvent.change(screen.getByRole('textbox'), { target: { value: recipient.email } })
  fireEvent.click(screen.getByText('E-mailadres opslaan'))
  await waitFor(() => expect(button).toBeEnabled())
  expect(zzpApi.customers.update).toHaveBeenCalledWith('c1', { email: recipient.email })
  expect(zzpApi.invoices.sendEmail).not.toHaveBeenCalled()
  fireEvent.click(button)
  fireEvent.click(button)
  await waitFor(() => expect(onSent).toHaveBeenCalledTimes(1))
  expect(zzpApi.invoices.sendEmail).toHaveBeenCalledTimes(1)
  expect(zzpApi.invoices.sendEmail).toHaveBeenCalledWith(invoice, recipient.email)
})

it('keeps a failed draft open and prevents stale confirmations from being replayed', async () => {
  vi.mocked(zzpApi.invoices.sendEmail).mockRejectedValue(new ApiHttpError('Ontvanger gewijzigd', { statusCode: 409 }))
  render(<Review />)
  const send = screen.getByRole('button', { name: 'Nu verzenden' })
  fireEvent.click(send)
  expect(await screen.findByRole('alert')).toHaveTextContent('Ontvanger gewijzigd')
  expect(send).toBeDisabled()
  expect(onSent).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('Als concept bewaren'))
  expect(onClose).toHaveBeenCalledOnce()
})

it('distinguishes copies from issuance and excludes cancelled and credited invoices', () => {
  render(<Review data={{ ...invoice, status: 'paid' }} />)
  expect(screen.getByRole('button', { name: 'Opnieuw verzenden' })).toBeEnabled()
  expect(screen.getByText(/betaalstatus blijft gelijk/)).toBeVisible()
  expect(canEmailInvoice({ ...invoice, status: 'cancelled' })).toBe(false)
  expect(canEmailInvoice({ ...invoice, credited_cents: 100 })).toBe(false)
})
