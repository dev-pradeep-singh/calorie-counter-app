import { Minus, Plus } from '@phosphor-icons/react'
import type { FoodItem } from '../lib/api'

const MACROS = ['calories', 'protein', 'carbs', 'fat', 'fiber'] as const
export type Totals = Record<(typeof MACROS)[number], number>

const isWeight = (unit: string) => /^(g|gm|gram|grams|ml|millilitre|milliliter)s?$/i.test(unit.trim())

/** Step for the +/- buttons: half a roti/katori, or a sensible chunk of grams. */
export const stepFor = (item: FoodItem) =>
  isWeight(item.unit) ? Math.max(25, Math.round(item.quantity / 4 / 25) * 25) : 0.5

const FRACTIONS: Record<number, string> = { 0.25: '¼', 0.5: '½', 0.75: '¾' }
export function formatQty(q: number) {
  const whole = Math.floor(q)
  const frac = FRACTIONS[Math.round((q - whole) * 100) / 100]
  if (frac) return whole ? `${whole}${frac}` : frac
  return String(Math.round(q * 10) / 10)
}

/** Nutrition for one item at a new quantity (the AI gives values for its own quantity). */
function scaled(item: FoodItem, qty: number, key: (typeof MACROS)[number]) {
  return item.quantity > 0 ? (item[key] * qty) / item.quantity : 0
}

export function sumItems(items: FoodItem[], qty: number[]): Totals {
  const t = { calories: 0, protein: 0, carbs: 0, fat: 0, fiber: 0 }
  items.forEach((item, i) => MACROS.forEach((k) => { t[k] += scaled(item, qty[i] ?? item.quantity, k) }))
  MACROS.forEach((k) => { t[k] = Math.round(t[k]) })
  return t
}

/** Each part of the meal (2 roti, 1 katori dal…) with +/- to correct what the AI saw. */
export function ItemBreakdown({ items, qty, onChange }: { items: FoodItem[]; qty: number[]; onChange: (qty: number[]) => void }) {
  const set = (i: number, value: number) => onChange(qty.map((q, j) => (j === i ? Math.max(0, value) : q)))
  return (
    <div className="items">
      <span className="field-label" id="items-label">What's on the plate</span>
      <ul className="item-list" aria-labelledby="items-label">
        {items.map((item, i) => {
          const q = qty[i] ?? item.quantity
          const step = stepFor(item)
          const kcal = Math.round(scaled(item, q, 'calories'))
          return (
            <li key={i} className={`item-row${q === 0 ? ' is-off' : ''}`}>
              <span className="item-info">
                <span className="item-name">{item.name}</span>
                <span className="item-kcal num">{kcal} kcal</span>
              </span>
              <span className="stepper">
                <button type="button" className="icon-btn" onClick={() => set(i, q - step)} disabled={q === 0}
                  aria-label={`Less ${item.name}`}><Minus size={18} weight="bold" aria-hidden /></button>
                <span className="stepper-value num" aria-live="polite">{formatQty(q)} {item.unit}</span>
                <button type="button" className="icon-btn" onClick={() => set(i, q + step)}
                  aria-label={`More ${item.name}`}><Plus size={18} weight="bold" aria-hidden /></button>
              </span>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
