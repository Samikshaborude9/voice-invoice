const inr = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const inrWhole = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

export const money = (n: number) => `₹${inr.format(n)}`
export const moneyShort = (n: number) => `₹${inrWhole.format(n)}`
export const qty = (n: number) => String(Number(n.toFixed(3)))
export const pct = (n: number) => (n ? `${Number(n.toFixed(2))}%` : '–')
export const date = (iso: string) =>
  new Date(iso).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
