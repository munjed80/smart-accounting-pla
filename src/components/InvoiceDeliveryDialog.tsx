import { useRef, useState } from 'react'
import { Download, Envelope, PaperPlaneTilt, SpinnerGap } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { zzpApi, type ZZPInvoice, type ZZPCustomer } from '@/lib/api'
import { parseApiError } from '@/lib/utils'
import { saveInvoicePdf } from '@/lib/invoicePdf'
import { formatAmountEUR, getStatusCodeFromError } from './shared/page-formatting'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from './ui/dialog'

export function canEmailInvoice(invoice: ZZPInvoice) {
  return invoice.status !== 'cancelled' && !invoice.credited_cents
}

export function InvoiceDeliveryDialog({ invoice, customer, justSaved, onClose, onCustomerSaved, onSent }: {
  invoice: ZZPInvoice
  customer?: ZZPCustomer
  justSaved: boolean
  onClose: () => void
  onCustomerSaved: (customer: ZZPCustomer) => void
  onSent: (sent: ZZPInvoice) => void
}) {
  const [busy, setBusy] = useState<'pdf' | 'address' | 'send' | null>(null)
  const [error, setError] = useState('')
  const [stale, setStale] = useState(false)
  const [address, setAddress] = useState('')
  const sending = useRef(false)
  const email = customer?.email?.trim()
  const draft = invoice.status === 'draft'
  const missingSeller = !invoice.seller_company_name && !invoice.seller_trading_name
  const canSend = canEmailInvoice(invoice) && !!email && !stale

  async function download() {
    setError('')
    setBusy('pdf')
    try {
      const pdf = await zzpApi.invoices.downloadPdf(invoice.id)
      saveInvoicePdf(pdf, invoice.invoice_number)
      toast.success('PDF-bestand gereed. Kies waar je het wilt bewaren.')
    } catch (e) {
      setError(parseApiError(e))
    } finally {
      setBusy(null)
    }
  }

  async function saveAddress() {
    if (!customer || email || busy) return
    setError('')
    setBusy('address')
    try {
      const updated = await zzpApi.customers.update(customer.id, { email: address.trim() })
      onCustomerSaved(updated)
    } catch (e) {
      setError(parseApiError(e))
    } finally {
      setBusy(null)
    }
  }

  async function send() {
    if (!canSend || !email || busy || sending.current) return
    sending.current = true
    setError('')
    setBusy('send')
    try {
      const result = await zzpApi.invoices.sendEmail(invoice, email)
      if (result.id !== invoice.id || result.status !== (draft ? 'sent' : invoice.status)) {
        throw new Error('Controleer de factuurstatus voordat je opnieuw verzendt.')
      }
      toast.success(`Factuur ${invoice.invoice_number} aangeboden aan de e-mailservice voor ${email}.`)
      onSent(result)
    } catch (e) {
      const status = getStatusCodeFromError(e)
      if (status === 409 || status === 404 || status === null) setStale(true)
      setError(status === null
        ? 'Geen verzendbevestiging ontvangen. Controleer de factuurstatus voordat je opnieuw verzendt.'
        : parseApiError(e))
      sending.current = false
    } finally {
      setBusy(null)
    }
  }

  return (
    <Dialog open onOpenChange={open => { if (!open && !busy) onClose() }}>
      <DialogContent className="flex flex-col gap-5 sm:max-w-md">
        <DialogHeader className="mt-auto text-left pr-6">
          <DialogTitle className="text-xl">
            {justSaved ? 'Concept opgeslagen' : draft ? 'Factuur verzenden' : 'Factuur opnieuw verzenden'}
          </DialogTitle>
          <DialogDescription>
            {draft
              ? 'Je concept is nog niet verzonden. Bij verzending wordt de factuur definitief.'
              : 'De klant krijgt een kopie. De betaalstatus blijft gelijk.'}
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-3 rounded-xl border bg-muted/40 p-4 text-sm">
          <div className="flex flex-wrap justify-between gap-2 font-semibold">
            <span className="break-all">{invoice.invoice_number}</span>
            <span className="tabular-nums">{formatAmountEUR(invoice.total_cents)}</span>
          </div>
          <div className="border-t pt-3">
            <p className="break-words font-medium">{invoice.customer_name || customer?.name}</p>
            {email && <p className="flex items-center gap-2 text-muted-foreground">
              <Envelope size={16} className="shrink-0" /><span className="break-all">{email}</span>
            </p>}
          </div>
          <Button className="w-full h-11 gap-2" variant="outline" disabled={!!busy} onClick={download}>
            {busy === 'pdf' ? <SpinnerGap className="animate-spin" /> : <Download />}
            {draft ? 'Concept downloaden (PDF)' : 'PDF downloaden'}
          </Button>
        </div>
        {draft && (missingSeller || !invoice.customer_address_street) && (
          <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm" role="status">
            {missingSeller && 'Bedrijfsnaam ontbreekt. Controleer je bedrijfsprofiel in Instellingen. '}
            {!invoice.customer_address_street && 'Het factuuradres van de klant ontbreekt.'}
          </p>
        )}
        {!email && customer && (
          <form className="space-y-2" onSubmit={event => { event.preventDefault(); void saveAddress() }}>
            <Label htmlFor="invoice-recipient">E-mailadres toevoegen aan deze klant</Label>
            <Input type="email" id="invoice-recipient" required maxLength={255} disabled={!!busy}
              pattern="[^\s@]+@[^\s@]+\.[^\s@]+" value={address} onChange={event => setAddress(event.target.value)} />
            <Button type="submit" variant="outline" disabled={!!busy || !address.trim()}>E-mailadres opslaan</Button>
          </form>
        )}
        {!customer && <p role="alert">Klant niet beschikbaar. Vernieuw de facturenlijst.</p>}
        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
        <DialogFooter className="mb-auto gap-2">
          <Button className="h-11" variant="outline" onClick={onClose} disabled={!!busy}>
            {draft ? 'Als concept bewaren' : 'Sluiten'}
          </Button>
          <Button className="h-11 gap-2" disabled={!canSend || !!busy} onClick={send}>
            {busy === 'send' ? <SpinnerGap className="animate-spin" /> : <PaperPlaneTilt />}
            {busy === 'send' ? 'Verzenden…' : draft ? 'Nu verzenden' : 'Opnieuw verzenden'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
