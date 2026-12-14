import { BrandLockup } from '@/components/BrandLockup'
import { useSeoMeta } from '@/hooks/useSeoMeta'
import { MarketingFooter } from '@/components/marketing/Footer'
import { CookieBanner } from '@/components/marketing/CookieBanner'
import { ArrowRight, Check } from 'lucide-react'

export const PrijzenPage = () => {
  useSeoMeta({
    title: 'Gratis toegang | ZZPers Hub',
    description: 'Gebruik ZZPers Hub gratis voor je facturen, uitgaven, uren en webshop. Ook voor je boekhouder, zonder einddatum.',
    canonical: 'https://zzpershub.nl/prijzen',
  })
  return <div className="min-h-screen bg-background text-foreground">
    <header className="border-b border-border"><div className="mx-auto flex max-w-6xl items-center justify-between gap-4 p-5">
      <a href="/" aria-label="ZZPers Hub — homepage"><BrandLockup size="md" /></a>
      <a className="text-sm font-medium" href="/login">Inloggen</a>
    </div></header>
    <main className="mx-auto max-w-6xl px-5 py-16 sm:py-24">
      <div className="max-w-2xl mb-12">
        <h1 className="text-4xl sm:text-5xl font-semibold tracking-tight leading-tight">Je administratie, <span className="text-primary">volledig gratis.</span></h1>
        <p className="text-muted-foreground mt-6 leading-relaxed">Gebruik alle functies zolang je wilt. Je hebt geen abonnement of betaalgegevens nodig.</p>
        <a href="/register" className="inline-flex items-center gap-8 rounded-lg bg-primary text-primary-foreground px-6 py-4 font-medium mt-7">Maak een gratis account <ArrowRight size={18} /></a>
      </div>
      <section className="grid gap-10 md:grid-cols-2 mt-16 border-t border-border pt-12">
        <div><h2 className="text-2xl font-semibold tracking-tight">Dit kun je gratis doen</h2><ul className="mt-6 space-y-3 text-sm">
          {['Facturen en offertes', 'Klanten en uitgaven met bijlagen', 'Urenregistratie en agenda', 'Btw-overzicht en documenten', 'Shopify- en WooCommerce-koppelingen', 'Samenwerken met je boekhouder', 'Gebruik op telefoon, tablet en computer'].map(text => <li className="flex items-start gap-3" key={text}><Check size={17} className="text-primary shrink-0" />{text}</li>)}
        </ul></div>
        <div className="rounded-xl border border-border bg-card p-7"><h2 className="text-2xl font-semibold tracking-tight">Voor boekhouders</h2><p className="mt-4 text-muted-foreground leading-relaxed">Beheer de administraties van je klanten vanuit één werkomgeving. Ook voor boekhouders is het gebruik van ZZPers Hub gratis.</p><a href="/contact" className="inline-flex items-center gap-3 text-primary font-medium mt-6">Contact opnemen <ArrowRight size={17} /></a></div>
      </section>
    </main>
    <MarketingFooter /><CookieBanner />
  </div>
}
